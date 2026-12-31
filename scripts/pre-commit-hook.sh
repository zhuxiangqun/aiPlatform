#!/bin/bash
# pre-commit — 快速预检：编译 + 文档同步
# 安装在: .git/hooks/pre-commit
# 跳过: git commit --no-verify

set -euo pipefail

WORKSPACE="$(git rev-parse --show-toplevel)"
PY="$(dirname "$(command -v python3)")/python3"

STAGED_ALL=$(git diff --cached --name-only --diff-filter=ACM || true)
STAGED_PY=$(printf '%s\n' "$STAGED_ALL" | grep '\.py$' | grep -v __pycache__ || true)
# 无 .py 时仍要对前端/YAML/能力账本跑 doc-sync（禁止整钩跳过）
STAGED_DOCSYNC=$(printf '%s\n' "$STAGED_ALL" | grep -E '\.(py|ts|tsx|ya?ml)$|AIPLAT_CAPABILITIES\.md|capability_registry\.yaml' | grep -v node_modules | grep -v __pycache__ || true)

if [ -z "$STAGED_PY" ] && [ -z "$STAGED_DOCSYNC" ]; then
    exit 0
fi

if [ -n "$STAGED_PY" ]; then
    echo ""
    echo "=== pre-commit: $(echo "$STAGED_PY" | wc -l) staged .py files ==="
else
    echo ""
    echo "=== pre-commit: no .py; doc-sync for ts/tsx/yaml/CAPABILITIES ==="
fi

# ── Step 1: Compile check (fast, 1-2s) ──
FAILED=0
for f in $STAGED_PY; do
    [ -z "$f" ] && continue
    if ! python3 -m py_compile "$WORKSPACE/$f" 2>/dev/null; then
        echo "  ❌ $f does not compile"
        FAILED=1
    fi
done
if [ "$FAILED" -eq 1 ]; then
    echo ""
    echo "  Aborting commit. Fix compilation errors first."
    exit 1
fi

# ── Step 1.5: Capability convergence guard (fast, ~2s; advisory, quiet) ──
# 为什么：全量合同扫描常有存量 ERROR；pre-commit 不阻断，也不刷 FAILED 横幅。
if [ -f "$WORKSPACE/scripts/capability_guard.sh" ]; then
    CAP_OUT=$(bash "$WORKSPACE/scripts/capability_guard.sh" 2>&1 || true)
    CAP_SUMMARY=$(printf '%s\n' "$CAP_OUT" | grep -E 'CAPABILITY GUARD (FAILED|PASSED)' | tail -1 || true)
    if printf '%s\n' "$CAP_OUT" | grep -q 'CAPABILITY GUARD FAILED'; then
        echo "  ⚠ Capability guard: advisory only${CAP_SUMMARY:+ — ${CAP_SUMMARY#*CAPABILITY GUARD FAILED: }}"
    elif [ -n "$CAP_SUMMARY" ]; then
        echo "  ✅ Capability guard: ${CAP_SUMMARY#*CAPABILITY GUARD PASSED: }"
    fi
fi

# ── Step 1.75: Detect new router files in core/api/routers/ ──
# Per app-module-layout.md, new application modules must NOT add routes in core/api/routers/
NEW_CORE_ROUTERS=$(git diff --cached --name-only --diff-filter=A | grep 'aiPlat-core/core/api/routers/.*\.py$' | grep -v __pycache__ || true)
if [ -n "$NEW_CORE_ROUTERS" ]; then
    echo ""
    echo "  ⚠️  New router file detected in core/api/routers/:"
    echo "$NEW_CORE_ROUTERS" | while read f; do echo "    → $f"; done
    echo ""
    echo "  Per app-module-layout.md, new application modules must place routes in:"
    echo "  aiPlat-platform/apps/{module}/api/routers.py — NOT core/api/routers/"
    echo ""
    echo "  If this is a core capability router (not an app module), add:"
    echo "  # core-routing: allowed (describe why this is a core capability)"
    echo "  as a comment on line 1 of the file to suppress this warning."
fi

# ── Step 1.8: Detect new hardcoded business strings in harness（硬阻断）──
# 目标：抓住 harness/engine **调用点**域名字面量（如 GraphIndex.load("fde-delivery")）。
# 为什么收窄：旧规则匹配任意 kebab-case 引号串，会把 utf-8 / skill id / prompt id 当域名误报。
# 范围：仅 core/harness + core/engine（apps/eval 等业务 tag 如 code-review-gold 不在此列）。
# 豁免：DomainRouter.PLATFORM_*_DOMAIN SSOT 常量定义、测试文件。
NEW_HARNESS_HARDCODES=$(
  git diff --cached -U0 --diff-filter=AM -- \
    'aiPlat-core/core/harness/**/*.py' \
    'aiPlat-core/core/engine/**/*.py' \
    ':(exclude)**/tests/**' \
    ':(exclude)**/test_*.py' \
    ':(exclude)**/*_test.py' \
  | grep -E '^\+[^+].*\.(load|open|get|classify|resolve|route)\(\s*"[a-z]+(-[a-z0-9]+)+"' \
  | grep -vE '#|__pycache__' \
  | grep -vE 'PLATFORM_[A-Z0-9_]*_DOMAIN[[:space:]]*=' \
  || true
)
if [ -n "$NEW_HARNESS_HARDCODES" ]; then
    echo ""
    echo "  ❌ New hardcoded domain-like strings in staged harness/engine (blocked):"
    echo "$NEW_HARNESS_HARDCODES" | head -10
    echo "  Per CLAUDE.md §5.29, harness must be kernel-agnostic. Use DomainRouter instead."
    echo "  (SSOT: DomainRouter.PLATFORM_*_DOMAIN / tests are exempt.)"
    echo ""
    exit 1
fi

# ── Step 1.85: media-pack / true_test SSOT 防回潮（staged 触及时跑）──
if printf '%s\n' "$STAGED_ALL" | grep -qE \
  'harness/(execution|maintenance)/|asset_boundary_rules\.ya?ml|check_harness_media_pack|check_capability_asset'; then
    if ! python3 "$WORKSPACE/scripts/check_harness_media_pack_debt.py" --ci >/dev/null 2>&1; then
        echo "  ❌ harness media-pack debt ratchet failed"
        echo "     Run: python3 scripts/check_harness_media_pack_debt.py --ci"
        exit 1
    fi
    if ! python3 "$WORKSPACE/scripts/check_capability_asset_lifecycle_gates.py" --ci >/dev/null 2>&1; then
        echo "  ❌ capability-asset lifecycle gates failed (incl. media_pack true_test SSOT)"
        echo "     Run: python3 scripts/check_capability_asset_lifecycle_gates.py --ci"
        exit 1
    fi
fi

# ── Step 1.86: F2 shim 登记 + 禁止 Compat 叶 shim 复活（staged 触及时跑）──
if printf '%s\n' "$STAGED_ALL" | grep -qE \
  'core/harness/|shim_retire_registry|check_shim_retire_registry'; then
    if ! python3 "$WORKSPACE/scripts/check_shim_retire_registry.py" >/dev/null 2>&1; then
        echo "  ❌ shim retire registry / Compat resurrect check failed"
        echo "     Run: python3 scripts/check_shim_retire_registry.py"
        exit 1
    fi
fi

# ── Step 2: Auto-sync CAPABILITIES.md ──
CAPS_CHANGED=$(echo "$STAGED_PY" | grep -c "AIPLAT_CAPABILITIES.md\|AIPLAT_ROADMAP.md" || true)
CAPS_CHANGED=${CAPS_CHANGED:-0}
NONCAPS_CHANGED=$(echo "$STAGED_PY" | grep -cv "AIPLAT_CAPABILITIES.md\|AIPLAT_ROADMAP.md\|__pycache__" || true)
NONCAPS_CHANGED=${NONCAPS_CHANGED:-0}

if [ "$NONCAPS_CHANGED" -gt 0 ]; then
    echo ""
    echo "  Auto-syncing CAPABILITIES.md..."
    if bash "$WORKSPACE/scripts/auto_sync_docs.sh" 2>&1 | tail -5; then
        # Stage the auto-updated CAPABILITIES.md if it changed
        if [ -f "$WORKSPACE/AIPLAT_CAPABILITIES.md" ] && ! git diff --cached --quiet "$WORKSPACE/AIPLAT_CAPABILITIES.md" 2>/dev/null; then
            git add "$WORKSPACE/AIPLAT_CAPABILITIES.md" 2>/dev/null || true
            echo "  ✅ CAPABILITIES.md auto-synced and staged"
        fi
    else
        echo "  ⚠ Auto-sync had issues (manual review recommended)"
    fi
    # ── Auto-fix stats table (recalculate from actual section counts) ──
    if ! python3 "$WORKSPACE/scripts/verify_capability_consistency.py" --fix 2>/dev/null; then
        echo "  ❌ CAPABILITIES.md stats auto-fix failed — manual review required"
        echo "     Run: python3 scripts/verify_capability_consistency.py"
        exit 1
    fi
fi

# ── Step 2.8: Whitepaper auto-sync (CAPABILITIES → status + five volumes) ──
WP_TRIGGERS=$(git diff --cached --name-only | grep -E \
  '^(AIPLAT_CAPABILITIES\.md|docs/reference/explanatory/whitepaper-suite\.yaml|docs/reference/framework/assessment-scores\.json|docs/reference/explanatory/commercial-value-model\.md|docs/reference/explanatory/ecosystem-partner-|docs/reference/explanatory/cases/|scripts/generate_platform_whitepaper\.py|scripts/generate_whitepaper_volumes\.py|scripts/sync_whitepapers\.sh)$' \
  || true)
if [ -n "$WP_TRIGGERS" ] || git diff --cached --name-only | grep -q '^AIPLAT_CAPABILITIES\.md$'; then
    echo ""
    echo "  Auto-syncing whitepapers (status + five volumes)..."
    if bash "$WORKSPACE/scripts/sync_whitepapers.sh" 2>&1 | tail -20; then
        git add \
          "$WORKSPACE/reports/whitepapers/aiplat-platform-status-whitepaper.md" \
          "$WORKSPACE/reports/whitepapers/volumes" \
          2>/dev/null || true
        echo "  ✅ Whitepapers regenerated and staged"
    else
        echo "  ❌ Whitepaper sync failed — run: bash scripts/sync_whitepapers.sh"
        exit 1
    fi
fi

# ── Step 2.5: Doc sync enforcement (CAPABILITIES / capability truth) ──
echo ""
bash "$WORKSPACE/scripts/verify_doc_sync.sh" --ci || {
  echo "❌ 文档同步检查失败 — 请更新对应文档后重试："
  echo "   · 新增/变更 public 能力 → AIPLAT_CAPABILITIES.md（+ 必要时 ROADMAP）"
  echo "   · Session peel / 架构进度 → ARCHITECTURE_STATUS.md + kickoff / managed-agents changelog"
  echo "   （在 commit message 里写 doc-sync 不会绕过本检查）"
  exit 1
}

# ── Step 2.55: L6 map integrity + claimed-path denylist (hard) ──
echo ""
echo "  L6: code_doc_map integrity + claimed-path denylist..."
python3 "$WORKSPACE/scripts/check_code_doc_map.py" --ci || {
  echo "❌ code_doc_map.yaml 指向不存在的文档 — 先修映射路径"
  exit 1
}
python3 "$WORKSPACE/scripts/check_doc_claimed_paths.py" --ci || {
  echo "❌ 文档假路径断言失败 — 去掉 As-Is 假路径或标注已删除/不存在"
  exit 1
}

# ── Step 2.56: Glossary SSOT（术语表实时同步）──
# 硬拦：<!-- glossary-need: Term --> 未在 docs/reference/glossary.md 定义
# --ci 默认关闭启发式建议（STATUS/计划文专名密度高，避免几百条 WARNING）
# 交互发现：python3 scripts/check_glossary_sync.py --changed --suggest
if git diff --cached --name-only --diff-filter=ACMR | grep -qE '\.md$'; then
  echo ""
  echo "  Glossary SSOT: check_glossary_sync.py --changed --ci..."
  python3 "$WORKSPACE/scripts/check_glossary_sync.py" --changed --ci || {
    echo "❌ 术语表未同步 — 在 docs/reference/glossary.md 表格增补一行"
    echo "   草稿: python3 scripts/check_glossary_sync.py --changed --print-stubs"
    echo "   别名: docs/reference/glossary_watch.yaml"
    exit 1
  }
fi

# ── Step 2.57: Session 进度写入旁路（Phase B6 ratchet）──
# 触发表：execution/session_events、pipeline_run_store、pipeline_execution、守卫脚本本身
if git diff --cached --name-only --diff-filter=ACMR | grep -qE \
  'harness/execution/(session_events|pipeline_run_store)|pipeline_execution\.py|check_session_progress_bypass|session_progress_bypass_allowlist'; then
  echo ""
  echo "  Session progress bypass: check_session_progress_bypass.py --ci..."
  python3 "$WORKSPACE/scripts/check_session_progress_bypass.py" --ci || {
    echo "❌ 进度写入旁路 — 经 emit_session_event，或登记 allowlist + # progress-bypass-ok"
    echo "   清单: python3 scripts/check_session_progress_bypass.py --inventory"
    exit 1
  }
fi

# ── Step 2.6: (folded into Step 2.5) capability truth gate via verify_doc_sync --ci ──
# Paths / consistency / registry caps_count / matrix full diff / code_doc_gap
# are enforced by scripts/verify_capability_truth.py --ci (called from verify_doc_sync).

# ── Step 2.7: registry → CAPABILITIES 方向同步 (P0-C3/P0-C5) ──
echo ""
echo "  Checking registry→docs sync..."
if python3 "$WORKSPACE/scripts/sync_registry_to_docs.py"; then
    echo "  ✅ registry → docs 已对齐"
else
    echo "  ⚠️  registry→docs 漂移 — 自动补登 (sync_registry_to_docs.py --fix)"
    if python3 "$WORKSPACE/scripts/sync_registry_to_docs.py" --fix; then
        git add AIPLAT_CAPABILITIES.md 2>/dev/null || true
        echo "  ✅ 已补登并 stage（⚠️ 待确认，非已认证）"
    else
        echo "  ❌ 补登失败（无章节映射或插入被拒）。禁止 || true 假绿。"
        echo "     手工: python3 scripts/sync_registry_to_docs.py --fix"
        exit 1
    fi
fi

# ── Step 3: 分流守卫 — 防止往 CLAUDE.md 新增状态型 §5.NNN (WARNING, 不阻断) ──
if echo "$STAGED_PY" | grep -q "CLAUDE.md" || git diff --cached --name-only | grep -q "aiPlat-core/CLAUDE.md"; then
    python3 "$WORKSPACE/scripts/guard_claude_status.py" --staged || true
fi

# ── Step 4: 接线完成度快速检查 (harness/management files only) ──
# 为什么：grep -c 无匹配时打印 0 且 exit 1；再 || echo 0 会得到 "0\n0"，[ 整数比较报错
HARNESS_CHANGED=$(echo "$STAGED_PY" | grep -c "harness/\|management/\|infrastructure/\|execution/\|evaluation/\|coordination/\|memory/\|knowledge/\|syscalls/\|context/\|routing/\|learning/\|scheduler/\|training/\|monitoring/" || true)
HARNESS_CHANGED=${HARNESS_CHANGED:-0}
if [ "$HARNESS_CHANGED" -gt 0 ]; then
    echo ""
    echo "  Checking caller wiring for harness/management changes..."
    if bash "$WORKSPACE/scripts/method_verify.sh" --staged --quiet 2>&1; then
        echo "  ✅ Wiring check: all staged methods have callers"
    else
        echo "  ❌ Wiring check FAILED: dead methods detected"
        echo "     Run: bash scripts/method_verify.sh for details"
        exit 1
    fi
fi

# ── Step 5: 路由重复检测 (routers/*.py files only) ──
ROUTER_CHANGED=$(echo "$STAGED_PY" | grep -c "routers/" || true)
ROUTER_CHANGED=${ROUTER_CHANGED:-0}
if [ "$ROUTER_CHANGED" -gt 0 ]; then
    echo ""
    echo "  Checking route duplication for router changes..."
    ROUTE_DUPES=$(python3 -c "
import ast, os
from collections import Counter

routers_dir = '$WORKSPACE/aiPlat-core/core/api/routers'
duplicates = []

for fname in sorted(os.listdir(routers_dir)):
    if not fname.endswith('.py') or fname == '__init__.py':
        continue
    fpath = os.path.join(routers_dir, fname)
    try:
        tree = ast.parse(open(fpath).read(), filename=fpath)
    except Exception:
        continue

    prefix = ''
    routes = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and hasattr(node.func, 'attr'):
            if node.func.attr == 'APIRouter':
                for kw in node.keywords:
                    if kw.arg == 'prefix' and isinstance(kw.value, ast.Constant):
                        prefix = kw.value.value
            if (isinstance(node.func, ast.Attribute) and
                hasattr(node.func, 'value') and
                hasattr(node.func.value, 'id') and
                node.func.value.id == 'router' and
                node.func.attr in ('get', 'post', 'put', 'delete', 'patch')):
                if node.args and isinstance(node.args[0], ast.Constant):
                    routes.append((prefix + node.args[0].value, node.func.attr.upper()))

    for (p, m), c in Counter(routes).items():
        if c > 1:
            duplicates.append(f'{fname}: {m} {p} (x{c})')

if duplicates:
    for d in duplicates:
        print(f'    {d}')
" 2>/dev/null)
    if [ -n "$ROUTE_DUPES" ]; then
        echo "  ❌ Route duplicates detected:"
        echo "$ROUTE_DUPES"
        echo "     Fix duplicate @router paths before committing."
        exit 1
    else
        echo "  ✅ No route duplicates detected"
    fi
fi

# ── Step 5.5: Python 可读性注释守卫（全平台 docstring / Args / 为什么）──
if [ -n "$STAGED_PY" ]; then
echo ""
echo "  Checking Python docstring readability on staged files..."
if ! python3 "$WORKSPACE/scripts/check_python_docstring_guard.py" --staged 2>&1; then
    echo ""
    echo "  ❌ Docstring guard failed. Fix module/public Args/「为什么」注释后再 commit。"
    echo "     规范: 工作区 CLAUDE.md 通用强制规则 3a"
    exit 1
fi

# ── Step 5.55: 借口注释 ratchet（Lauren P2）──
if git diff --cached --name-only | grep -qE '\.(py|ts|tsx|js|jsx)$'; then
    echo ""
    echo "  Checking excuse-comment ratchet on staged files..."
    if ! python3 "$WORKSPACE/scripts/check_excuse_comments.py" --check --staged 2>&1; then
        echo ""
        echo "  ❌ Excuse-comment ratchet failed. Fix root cause or add excuse-ok: <reason≥15>."
        echo "     Do not rebuild baseline to mask new excuses."
        exit 1
    fi
fi

# ── Step 5.56: arch_guard message 质量 ratchet（Lauren §4）──
if git diff --cached --name-only | grep -qE 'arch_guard_rules\.yaml$|check_arch_guard_messages\.py$|arch_guard_messages_baseline\.txt$'; then
    echo ""
    echo "  Checking arch_guard message quality ratchet..."
    if ! python3 "$WORKSPACE/scripts/check_arch_guard_messages.py" --check 2>&1; then
        echo ""
        echo "  ❌ Weak arch_guard message(s). Add correct-path guidance (≥40 chars + 应/走/Use/via/…)."
        echo "     Do not rebuild baseline to mask new weak messages."
        exit 1
    fi
fi

# ── Step 5.57: 规范↔守卫漂移（触达 index/map/rules/CLAUDE/baseline 时；默认 STRICT）──
if git diff --cached --name-only | grep -qE \
  'norm_index\.ya?ml$|norm_index\.schema\.md$|arch_guard_norm_map\.ya?ml$|arch_guard_rules\.ya?ml$|arch_guard_legacy_unmapped\.txt$|boundary_rules\.ya?ml$|(^|/)CLAUDE\.md$|check_norm_guard_drift\.py$|report_norm_guard_p0\.py$'; then
    echo ""
    echo "  Checking norm↔guard drift (STRICT default; AIPLAT_NORM_GUARD_DRIFT_STRICT=0 to warn-only)..."
    if ! python3 "$WORKSPACE/scripts/check_norm_guard_drift.py" 2>&1; then
        if [ "${AIPLAT_NORM_GUARD_DRIFT_STRICT:-1}" = "0" ]; then
            echo "  ⚠️  Norm↔guard drift warnings (non-blocking via STRICT=0)."
        else
            echo ""
            echo "  ❌ Norm↔guard drift failed. Fix map/index/baseline/boundary_rules before commit."
            exit 1
        fi
    fi
fi

# ── Step 6: Architecture guard (quick) — catch new violations before commit ──
echo ""
echo "  Running architecture guard (quick)..."
if ! bash "$WORKSPACE/scripts/architecture_guard.sh" --quick 2>&1; then
    echo ""
    echo "  ❌ Architecture guard found violations. Fix before committing."
    exit 1
fi
fi

echo "  ✓ pre-commit checks passed"
echo ""

# ── Step 1.9: Detect new routes missing response_model ──
NEW_ROUTES_WITHOUT_MODEL=$(git diff --cached -U0 | grep -E '^\+.*@router\.(get|post|put|delete)' | grep -v "response_model" | grep -v "#\|__pycache__" || true)
if [ -n "$NEW_ROUTES_WITHOUT_MODEL" ]; then
    echo ""
    echo "  ⚠️  New route(s) added without response_model:"
    echo "$NEW_ROUTES_WITHOUT_MODEL" | head -5 | while read line; do echo "    $line"; done
    echo "  Per §5.76, add response_model=Dict[str, Any] or specific Pydantic model."
    echo ""
fi

# ── Phase 42: Verify capability count consistency ──
if [ -z "${SKIP_CAPABILITY_CHECK:-}" ]; then
    bash "$WORKSPACE/scripts/verify_capability_counts.sh" || {
        echo "  ❌ Capability count drift detected. Fix hardcoded numbers or run:"
        echo "     bash scripts/verify_capability_counts.sh"
        exit 1
    }
    echo "  ✅ Capability counts consistent"
fi

# ── Phase 43: Capability-to-consumer traceability ──
if [ -z "${SKIP_CAPABILITY_CONSUMERS:-}" ]; then
    if bash "$WORKSPACE/scripts/verify_capability_consumers.sh"; then
        :
    else
        echo "  ⚠️  Capability consumer check non-zero"
        echo "     默认 advisory。BLOCK_CAPABILITY_GAP=1 或 STRICT_REGISTRY=1 时阻断。"
        if [ "${BLOCK_CAPABILITY_GAP:-}" = "1" ] || [ "${STRICT_REGISTRY:-}" = "1" ]; then
            exit 1
        fi
    fi
fi

# ── Phase 43: Capability auto-registration check ──
if [ -z "${SKIP_CAP_REGISTRATION:-}" ]; then
    bash "$WORKSPACE/scripts/cap" check || {
        echo ""
        echo "  ❌ Unregistered capabilities detected."
        echo "  → Run: cap auto-register"
        echo "  → Fill in the TODO fields in each draft"
        echo "  → Stage the updated registry: git add $WORKSPACE/aiPlat-core/core/capability_registry.yaml"
        echo "  → Commit again."
        echo ""
        echo "  (Set SKIP_CAP_REGISTRATION=1 to bypass, not recommended)"
        exit 1
    }
    echo "  ✅ All capabilities registered"
fi

# ── Phase 43b: G5 CAPS↔registry dual register (quality-guarantee B0) ──
if [ -z "${SKIP_DUAL_CAPABILITY_REGISTER:-}" ]; then
    _DUAL_BASE="origin/main"
    if ! git rev-parse --verify "$_DUAL_BASE" >/dev/null 2>&1; then
        _DUAL_BASE="HEAD"
    fi
    if ! python3 "$WORKSPACE/scripts/check_dual_capability_register.py" --base "$_DUAL_BASE"; then
        echo "  ❌ G5 dual capability register failed (CAPS↔registry)."
        echo "  → Update AIPLAT_CAPABILITIES.md and capability_registry.yaml together."
        echo "  → (Set SKIP_DUAL_CAPABILITY_REGISTER=1 to bypass, not recommended)"
        exit 1
    fi
    echo "  ✅ G5 dual capability register"
fi

# ── Phase 43c: footprint ladder (NORM-COST-001; >3 zero-caller hard) ──
if [ -z "${SKIP_FOOTPRINT_LADDER:-}" ]; then
    _FP_BASE="origin/main"
    if ! git rev-parse --verify "$_FP_BASE" >/dev/null 2>&1; then
        _FP_BASE="HEAD"
    fi
    _FP_ARGS=(--base "$_FP_BASE")
    if [ "${AIPLAT_FOOTPRINT_WARN_ONLY:-0}" = "1" ]; then
        _FP_ARGS+=(--warn-only)
    elif [ "${AIPLAT_FOOTPRINT_STRICT:-1}" != "0" ]; then
        _FP_ARGS+=(--strict)
    fi
    if ! python3 "$WORKSPACE/scripts/check_footprint_ladder.py" "${_FP_ARGS[@]}"; then
        echo "  ❌ Footprint ladder failed (>3 new production .py with 0 callers)."
        echo "  → Wire callers before adding more files, or set SKIP_FOOTPRINT_LADDER=1 (not recommended)."
        exit 1
    fi
    echo "  ✅ Footprint ladder"
fi

# ── Phase 43d: skip_claude_md allowlist (NORM-INJECT-001; default STRICT) ──
if [ -z "${SKIP_SKIP_CLAUDE_ALLOWLIST:-}" ]; then
    if [ "${AIPLAT_SKIP_CLAUDE_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_skip_claude_md_allowlist.py" --strict; then
            echo "  ❌ skip_claude_md outside allowlist (NORM-INJECT-001)."
            echo "  → Prefer slim inject; or register file+reason in scripts/baselines/skip_claude_md_allowlist.yaml"
            exit 1
        fi
    else
        if ! python3 "$WORKSPACE/scripts/check_skip_claude_md_allowlist.py"; then
            echo "  ❌ skip_claude_md outside allowlist (NORM-INJECT-001)."
            echo "  → Prefer slim inject; or register file+reason in scripts/baselines/skip_claude_md_allowlist.yaml"
            exit 1
        fi
    fi
    echo "  ✅ skip_claude_md allowlist"
fi

# ── Phase 43e: platform→CoreFacade (NORM-API-001; default hard) ──
if [ -z "${SKIP_PLATFORM_COREFACADE:-}" ]; then
    if [ "${AIPLAT_PLATFORM_FACADE_WARN_ONLY:-0}" = "1" ]; then
        if ! python3 "$WORKSPACE/scripts/check_platform_corefacade.py" --warn-only; then
            echo "  ❌ platform must use CoreFacade (no core.harness import / PipelineEngine())."
            echo "  → Fix imports or set SKIP_PLATFORM_COREFACADE=1"
            exit 1
        fi
    else
        if ! python3 "$WORKSPACE/scripts/check_platform_corefacade.py"; then
            echo "  ❌ platform must use CoreFacade (no core.harness import / PipelineEngine())."
            echo "  → Fix imports or set AIPLAT_PLATFORM_FACADE_WARN_ONLY=1 / SKIP_PLATFORM_COREFACADE=1"
            exit 1
        fi
    fi
    echo "  ✅ platform→CoreFacade"
fi

# ── Phase 43f: ReActLoop allowlist (NORM-RUNTIME-002; default STRICT) ──
if [ -z "${SKIP_REACTLOOP_ALLOWLIST:-}" ]; then
    if [ "${AIPLAT_REACTLOOP_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_reactloop_allowlist.py" --strict; then
            echo "  ❌ ReActLoop( outside allowlist (NORM-RUNTIME-002)."
            echo "  → Prefer PipelineEngine; or register scripts/baselines/reactloop_allowlist.yaml"
            exit 1
        fi
    else
        if ! python3 "$WORKSPACE/scripts/check_reactloop_allowlist.py"; then
            echo "  ❌ ReActLoop( outside allowlist (NORM-RUNTIME-002)."
            echo "  → Prefer PipelineEngine; or register scripts/baselines/reactloop_allowlist.yaml"
            exit 1
        fi
    fi
    echo "  ✅ ReActLoop allowlist"
fi

# ── Phase 43g: policy single-check allowlist (NORM-POLICY-001; default STRICT) ──
if [ -z "${SKIP_POLICY_SINGLE_CHECK:-}" ]; then
    if [ "${AIPLAT_POLICY_SINGLE_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_policy_single_check.py" --strict; then
            echo "  ❌ permission-check outside allowlist (NORM-POLICY-001)."
            echo "  → Route through PolicyGate; or register scripts/baselines/policy_single_check_allowlist.yaml"
            exit 1
        fi
    else
        if ! python3 "$WORKSPACE/scripts/check_policy_single_check.py"; then
            echo "  ❌ permission-check outside allowlist (NORM-POLICY-001)."
            echo "  → Route through PolicyGate; or register scripts/baselines/policy_single_check_allowlist.yaml"
            exit 1
        fi
    fi
    echo "  ✅ policy single-check allowlist"
fi

# ── Phase 43h: workflow config.prompt fingerprint (NORM-CONTENT-003; default STRICT) ──
if [ -z "${SKIP_WORKFLOW_PROMPT_FINGERPRINT:-}" ]; then
    if [ "${AIPLAT_WORKFLOW_PROMPT_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_workflow_prompt_fingerprint.py" --strict; then
            echo "  ❌ workflow config.prompt fingerprint (NORM-CONTENT-003)."
            echo "  → Move SOP to AGENT.md / prompt_extra / prompt_loader; or register baseline"
            exit 1
        fi
    else
        if ! python3 "$WORKSPACE/scripts/check_workflow_prompt_fingerprint.py"; then
            echo "  ❌ workflow config.prompt fingerprint (NORM-CONTENT-003)."
            echo "  → Move SOP to AGENT.md / prompt_extra / prompt_loader; or register baseline"
            exit 1
        fi
    fi
    echo "  ✅ workflow prompt fingerprint"
fi

# ── Phase 43i: mgmt menu plane (NORM-MGMT-001; default STRICT) ──
if [ -z "${SKIP_MGMT_MENU_PLANE:-}" ]; then
    if [ "${AIPLAT_MGMT_MENU_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_mgmt_menu_plane.py" --strict; then
            echo "  ❌ menu visibility in core/infra (NORM-MGMT-001)."
            echo "  → Keep ROLE_MENUS in management roleMenuAccess; or register mgmt_menu_plane_allowlist.yaml"
            exit 1
        fi
    else
        if ! python3 "$WORKSPACE/scripts/check_mgmt_menu_plane.py"; then
            echo "  ❌ menu visibility in core/infra (NORM-MGMT-001)."
            echo "  → Keep ROLE_MENUS in management roleMenuAccess; or register mgmt_menu_plane_allowlist.yaml"
            exit 1
        fi
    fi
    echo "  ✅ mgmt menu plane"
fi

# ── Phase 43j: HITL L1 reason golden (NORM-HITL-001; default STRICT) ──
if [ -z "${SKIP_HITL_L1_REASON:-}" ]; then
    if [ "${AIPLAT_HITL_L1_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_hitl_l1_reason_codes.py" --strict; then
            echo "  ❌ HITL L1 reason/golden drift (NORM-HITL-001)."
            echo "  → Align FE/BE drop_reason; keep HITL wait tests; or rebuild hitl_l1_reason_codes_golden.yaml"
            exit 1
        fi
    else
        if ! python3 "$WORKSPACE/scripts/check_hitl_l1_reason_codes.py"; then
            echo "  ❌ HITL L1 reason/golden drift (NORM-HITL-001)."
            echo "  → Align FE/BE drop_reason; keep HITL wait tests; or rebuild hitl_l1_reason_codes_golden.yaml"
            exit 1
        fi
    fi
    echo "  ✅ hitl L1 reason codes"
fi

# ── Phase 43k: break-glass expire/schema (fix #5) ──
if [ -z "${SKIP_BREAK_GLASS:-}" ]; then
    if ! python3 "$WORKSPACE/scripts/check_break_glass.py"; then
        echo "  ❌ break_glass invalid/expired."
        echo "  → Fill .aiplat/break_glass/*.yaml per scripts/baselines/break_glass.schema.md; expired entries need follow_up_pr"
        exit 1
    fi
    echo "  ✅ break_glass"
fi

# ── Phase 43l: C4 security-review fallback (default STRICT; AIPLAT_SECURITY_REVIEW_STRICT=0 warn-only) ──
if [ -z "${SKIP_SECURITY_REVIEW_FALLBACK:-}" ]; then
    if [ "${AIPLAT_SECURITY_REVIEW_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_security_review_fallback.py" --strict; then
            echo "  ❌ C4: bot unavailable without security-review label."
            echo "  → Add PR label security-review + human review note; do not comment out guards"
            exit 1
        fi
    else
        python3 "$WORKSPACE/scripts/check_security_review_fallback.py" || true
    fi
    echo "  ✅ security-review fallback"
fi

# ── Phase 43m: contract semantic probes D1 (default STRICT; AIPLAT_CONTRACT_PROBES_STRICT=0 warn-only) ──
if [ -z "${SKIP_CONTRACT_PROBES:-}" ]; then
    if [ "${AIPLAT_CONTRACT_PROBES_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/contract_probes/run_all.py" --strict; then
            echo "  ❌ contract probes failed (G2)."
            echo "  → Fix run/session/auth/facade semantics; changelog alone is not enough"
            exit 1
        fi
    else
        python3 "$WORKSPACE/scripts/contract_probes/run_all.py" || true
    fi
    echo "  ✅ contract probes"
fi

# ── Phase 43n: SYS_ARCH changelog probes D2 (default STRICT; AIPLAT_SYS_ARCH_PROBES_STRICT=0 warn-only) ──
if [ -z "${SKIP_SYS_ARCH_PROBES:-}" ]; then
    if [ "${AIPLAT_SYS_ARCH_PROBES_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_sys_arch_changelog_probes.py" --strict; then
            echo "  ❌ SYS_ARCH changelog probes/length (D2)."
            echo "  → Add probes: all|n/a|... on sensitive claims; or --apply-archive"
            exit 1
        fi
    else
        python3 "$WORKSPACE/scripts/check_sys_arch_changelog_probes.py" || true
    fi
    echo "  ✅ sys_arch changelog probes"
fi

# ── Phase 43o: quality-guarantee replay set (Phase G; default STRICT) ──
if [ -z "${SKIP_QG_REPLAY:-}" ]; then
    if [ "${AIPLAT_QG_REPLAY_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_quality_guarantee_replay.py" --strict; then
            echo "  ❌ quality_guarantee replay incomplete or fixtures failed (Phase G)."
            echo "  → Fill scripts/baselines/quality_guarantee_replay_prs.yaml (≥4/5); keep fixture catches green"
            exit 1
        fi
    else
        python3 "$WORKSPACE/scripts/check_quality_guarantee_replay.py" || true
    fi
    echo "  ✅ quality_guarantee replay"
fi

# ── Phase 43p: capability-entry uniqueness (NORM-API-001; default STRICT) ──
if [ -z "${SKIP_CAP_ENTRY:-}" ]; then
    if [ "${AIPLAT_CAP_ENTRY_STRICT:-1}" != "0" ]; then
        if ! python3 "$WORKSPACE/scripts/check_capability_entry_uniqueness.py" --strict; then
            echo "  ❌ capability-entry uniqueness: new parallel def pair (same name + ≥3 param overlap)."
            echo "  → Converge to one CoreFacade entry, or review + --write-baseline after justification"
            exit 1
        fi
    else
        python3 "$WORKSPACE/scripts/check_capability_entry_uniqueness.py" --warn-only || true
    fi
    echo "  ✅ capability-entry uniqueness"
fi

# ── Phase 46: Entity registration guard (agent_type, API key, directory whitelist) ──
if [ -z "${SKIP_ENTITY_GUARD:-}" ]; then
    ENTITY_ISSUES=0

    # P1: 禁止 os.getenv("DEEPSEEK_API_KEY") — 必须走 get_llm_api_key()
    if echo "$STAGED_PY" | xargs grep -l 'os\.getenv.*DEEPSEEK_API_KEY\|os\.getenv.*AIPLAT_LLM_API_KEY' 2>/dev/null | grep -v 'llm_env.py\|model_injection.py\|infra' > /tmp/precommit_apikey.txt; then
        echo "  ❌ Direct os.getenv(API_KEY) detected in staged files:"
        cat /tmp/precommit_apikey.txt | sed 's/^/     /'
        echo "     → Use get_llm_api_key() from core.harness.utils.llm_env instead"
        ENTITY_ISSUES=1
    fi

    # P2: AGENT.md 目录白名单 — engine / workspace_seeds / ~/.aiplat / Pi Runtime fixtures
    NEW_AGENTS=$(git diff --cached --name-only --diff-filter=A | grep 'AGENT\.md$' || true)
    for f in $NEW_AGENTS; do
        if ! echo "$f" | grep -qE '(engine/agents/|workspace_seeds/agents/|\.aiplat/agents/|packages/aiplat-pi-runtime/)'; then
            echo "  ❌ New AGENT.md outside allowed directories: $f"
            echo "     → Allowed: core/engine/agents/, workspace_seeds/agents/, ~/.aiplat/agents/, or packages/aiplat-pi-runtime/"
            ENTITY_ISSUES=1
        fi
    done

    # P3: SKILL.md 目录白名单 — engine / workspace_seeds / ~/.aiplat / Pi Runtime package skills
    NEW_SKILLS=$(git diff --cached --name-only --diff-filter=A | grep 'SKILL\.md$' || true)
    for f in $NEW_SKILLS; do
        if ! echo "$f" | grep -qE '(engine/skills/|workspace_seeds/skills/|workspace_seeds/factory_sanitize/|\.aiplat/skills/|packages/aiplat-pi-runtime/|\.cursor/skills/)'; then
            echo "  ❌ New SKILL.md outside allowed directories: $f"
            echo "     → Allowed: core/engine/skills/, workspace_seeds/skills/, factory_sanitize/, ~/.aiplat/skills/, packages/aiplat-pi-runtime/, or .cursor/skills/"
            ENTITY_ISSUES=1
        fi
    done

    # P3.5: engine SKILL.md / skill_quality 变更时跑全量质量 lint（handler 配对 / FILE 错绑 / no-op）
    if git diff --cached --name-only | grep -qE '(engine/skills/.*/SKILL\.md|lint_rules/skill_quality\.py|scripts/lint_engine_skills\.py)'; then
        echo "  → Engine skill quality lint (scripts/lint_engine_skills.py)..."
        if ! python3 "$WORKSPACE/scripts/lint_engine_skills.py"; then
            echo "  ❌ Engine skill quality lint failed"
            echo "     → Fix SKILL.md debt or run: python3 scripts/lint_engine_skills.py"
            ENTITY_ISSUES=1
        else
            echo "  ✅ Engine skill quality lint passed"
        fi
    fi

    # P3.6: E4 cost ladder — new Syscall / MCP seeds must justify L6 rung (CLAUDE.md §20)
    if git diff --cached --name-only | grep -qE '(harness/syscalls/.*\.py|workspace_seeds/mcps/.*/server\.yaml|scripts/check_cost_ladder\.py|baselines/cost_ladder_)'; then
        echo "  → Cost ladder ratchet (scripts/check_cost_ladder.py --check --staged)..."
        if ! python3 "$WORKSPACE/scripts/check_cost_ladder.py" --check --staged; then
            echo "  ❌ Cost ladder: new Syscall/MCP without quality proof or # ladder-ok: <reason≥15>"
            echo "     → Add proof template (why_not_1..4 / rung / blast_radius) or ladder-ok; then: python3 scripts/check_cost_ladder.py --rebuild"
            ENTITY_ISSUES=1
        else
            echo "  ✅ Cost ladder passed"
        fi
    fi

    # P3.7: O2 team YAML vs AGENT.md profile drift (advisory unless AIPLAT_YAML_DRIFT_STRICT=1)
    if git diff --cached --name-only | grep -qE '(workspace_seeds/.*/.*team.*\.ya?ml|workspace_seeds/teams/|/\.aiplat/teams/|scripts/lint_team_yaml_profile_drift\.py)'; then
        echo "  → Team YAML profile drift lint (O2)..."
        # bash 3.2 + set -u：空数组 "${arr[@]}" 会 unbound；用 ${var:+flag} 替代
        if ! python3 "$WORKSPACE/scripts/lint_team_yaml_profile_drift.py" \
            ${AIPLAT_YAML_DRIFT_STRICT:+--strict}; then
            echo "  ❌ Team YAML profile drift (strict mode)"
            echo "     → Align architecture_profile/execution_backend or add # drift-ok: <reason>"
            ENTITY_ISSUES=1
        else
            echo "  ✅ Team YAML drift lint complete"
        fi
    fi

    # P4: 禁止新增 response_model=dict
    if echo "$STAGED_PY" | xargs grep -l 'response_model=dict\b' 2>/dev/null | grep -v '# noqa: legacy-response-model' > /tmp/precommit_dict.txt; then
        echo "  ⚠️  New response_model=dict detected (advisory):"
        cat /tmp/precommit_dict.txt | sed 's/^/     /'
        echo "     → Use typed Pydantic response_model instead of dict"
    fi

    if [ "$ENTITY_ISSUES" -eq 1 ]; then
        echo ""
        echo "  ❌ Entity registration violations detected."
        echo "  → Set SKIP_ENTITY_GUARD=1 to bypass (not recommended)"
        exit 1
    fi
    echo "  ✅ Entity registration guard passed"
fi

# ── Phase 45: Architecture pattern compliance ──
# 为什么：脚本默认 BLOCK_ARCH_PATTERNS=1 且 exit 1；hook 不得吞退出码，否则「阻断」名存实亡
if [ -z "${SKIP_ARCH_PATTERNS:-}" ]; then
    bash "$WORKSPACE/scripts/verify_architecture_patterns.sh" || {
        echo "  ❌ Architecture pattern compliance failed (blocking commit)."
        echo "     Set SKIP_ARCH_PATTERNS=1 to skip (NOT recommended)."
        echo "     Set BLOCK_ARCH_PATTERNS=0 for warnings-only inside the verifier."
        exit 1
    }
fi

# ── Engine layer compliance (pre-commit-engine-guard) ──
bash "$WORKSPACE/scripts/pre-commit-engine-guard.sh" || {
    echo "  ❌ Engine layer compliance violations — fix before commit"
    exit 1
}

# ── Physical merge gates (inflation + shape; warn→block via YAML block_after) ──
if [ -n "${SKIP_PHYSICAL_GATES:-}" ]; then
    # SKIP is visible debt — append gate_meta skip event (never silent)
    echo "=== Pre-commit: SKIP_PHYSICAL_GATES set — recording gate_meta skip ==="
    PYTHONPATH="$WORKSPACE/aiPlat-core${PYTHONPATH:+:$PYTHONPATH}" \
        "$PY" "$WORKSPACE/scripts/record_gate_meta.py" --skip \
        --env SKIP_PHYSICAL_GATES --source pre-commit 2>/dev/null || true
elif [ -f "$WORKSPACE/scripts/check_physical_merge_gates.py" ]; then
    echo "=== Pre-commit: Physical merge gates (staged) ==="
    if ! PYTHONPATH="$WORKSPACE/aiPlat-core${PYTHONPATH:+:$PYTHONPATH}" \
        "$PY" "$WORKSPACE/scripts/check_physical_merge_gates.py" --staged; then
        echo "  ❌ Physical merge gates blocked this commit"
        echo "     → Shrink diff / fix shape, or add dated exemption in physical_merge_gates.yaml"
        echo "     → SKIP_PHYSICAL_GATES=1 to bypass (not recommended; recorded as skip_rate)"
        exit 1
    fi
fi
