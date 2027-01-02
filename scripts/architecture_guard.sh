#!/usr/bin/env bash
# ============================================================================
# architecture_guard.sh — architecture compliance checker (delegates to Python)
#
# Rules are defined in:
#   aiPlat-core/core/management/arch_guard_rules.yaml     (declarative grep rules)
#   aiPlat-core/core/management/arch_guard_rules/*.py     (complex checks)
#   scripts/guard_frontend.py                              (frontend proxy + API contract)
#
# CONTROL FLOW: failure AGGREGATION (not `set -e` short-circuit). Every check runs
# so ALL problems are visible; a non-zero step no longer skips the rest. The final
# exit code is non-zero iff any aggregated step failed. The fast tool_correctness
# subset runs here; the heavy self-tests (which invoke real full-repo scripts and
# run 30-135s) are marked `slow` and run separately (`pytest -m slow`).
#
# Usage:
#   bash scripts/architecture_guard.sh          # full scan
#   bash scripts/architecture_guard.sh --quick  # fast scan (skips non-critical checks)
# ============================================================================

set -uo pipefail
WORKSPACE_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$WORKSPACE_ROOT"

FAIL=0
GP_PY="python3"
[ -x "$WORKSPACE_ROOT/.venv/bin/python" ] && GP_PY="$WORKSPACE_ROOT/.venv/bin/python"
# Phase H：全门禁墙钟（供 posture ci_gate_duration / §99t 预算）
QG_CI_GATE_START=$(date +%s)

# ── Mode selection ──
QUICK_MODE=false
if [ "${1:-}" = "--quick" ]; then
    QUICK_MODE=true
fi

sep() { echo "═══════════════════════════════════════════════════════════════"; }

# ══════════════════════════════════════════════════════════════
# Step 0: Meta-Guard — verify the guard infrastructure is healthy
# Catches YAML breakage (silent rule skip), missing files, etc.
# ══════════════════════════════════════════════════════════════
echo ""; sep; echo "  META-GUARD: infrastructure self-check"; sep
python3 -c "
import yaml, sys, os
try:
    with open('aiPlat-core/core/management/arch_guard_rules.yaml') as f:
        data = yaml.safe_load(f)
    rules = data.get('rules', [])
    if len(rules) < 100:
        print(f'SELF-CHECK FAIL: only {len(rules)} rules loaded (expected >=100)')
        print(f'arch_guard_rules.yaml may be broken — rules silently skipped')
        sys.exit(1)
    print(f'SELF-CHECK PASS: {len(rules)} YAML rules loaded')
except yaml.YAMLError as e:
    print(f'SELF-CHECK FAIL: YAML parse error — {e}')
    sys.exit(1)
except FileNotFoundError:
    print('SELF-CHECK FAIL: arch_guard_rules.yaml not found')
    sys.exit(1)
" || { echo "  ❌ Meta-guard FAILED — guard broken, fix before running"; exit 1; }

# Shared PID array
ALL_PIDS=()

# ══════════════════════════════════════════════════════════════
# Phase 1 — guard scripts (parallel)
# ══════════════════════════════════════════════════════════════
echo ""; sep; echo "  GUARD SCRIPTS: ast_behavior + frontend + architecture + capability + evidence (bg)"; sep

FAIL_AST=0; FAIL_FE=0; FAIL_ARCH=0; FAIL_CAP=0; FAIL_EV=0; FAIL_UNDEF=0; FAIL_RULE=0; FAIL_LADDER=0; FAIL_YAML_DRIFT=0; FAIL_NORM_DRIFT=0

python3 scripts/guard_ast_behavior.py "$@" &
PID_AST=$!
python3 scripts/guard_frontend.py &
PID_FE=$!
python3 scripts/architecture_guard.py "$@" &
PID_ARCH=$!
if ! $QUICK_MODE && [ -z "${SKIP_CAP_CONV:-}" ]; then
    python3 aiPlat-core/core/management/capability_convergence.py "$@" --force &
    PID_CAP=$!
else
    PID_CAP=0
fi
python3 scripts/verify_claude_md_evidence.py --strict &
PID_EV=$!

# P0-C7: Rule golden sample — guard rules self-check (\| anti-pattern + re compile)
python3 scripts/rule_golden_sample.py &
PID_RULE=$!

# guard_undefined_names (2026-08-19): AST 级函数内未定义符号（NameError 隐患）
# 背景: ruff F821 被 pyproject ignore + py_compile 只查语法 → PipelineConfig 案例漏检
python3 scripts/guard_undefined_names.py &
PID_UNDEF=$!

# E4: cost ladder ratchet — new Syscall/MCP beyond baseline need CAPABILITIES / # ladder-ok
python3 scripts/check_cost_ladder.py --check &
PID_LADDER=$!

# O2: team YAML vs AGENT.md profile drift (default WARNING / exit 0; set AIPLAT_YAML_DRIFT_STRICT=1 to hard-fail)
if [ "${AIPLAT_YAML_DRIFT_STRICT:-}" = "1" ]; then
  python3 scripts/lint_team_yaml_profile_drift.py --strict &
else
  python3 scripts/lint_team_yaml_profile_drift.py &
fi
PID_YAML_DRIFT=$!

# Norm↔Guard drift（默认 STRICT 硬拦；AIPLAT_NORM_GUARD_DRIFT_STRICT=0 降为 WARNING）
python3 scripts/check_norm_guard_drift.py >/tmp/aiplat_norm_drift.txt 2>&1 &
PID_NORM_DRIFT=$!

wait $PID_AST || FAIL_AST=1
wait $PID_UNDEF || FAIL_UNDEF=1
wait $PID_FE || FAIL_FE=1
wait $PID_ARCH || FAIL_ARCH=1
[ "$PID_CAP" != "0" ] && { wait $PID_CAP || FAIL_CAP=1; }
wait $PID_EV || FAIL_EV=1
wait $PID_RULE || FAIL_RULE=1
wait $PID_LADDER || FAIL_LADDER=1
wait $PID_YAML_DRIFT || FAIL_YAML_DRIFT=1
wait $PID_NORM_DRIFT || FAIL_NORM_DRIFT=1
[ "$FAIL_AST" -ne 0 ] && FAIL=1
[ "$FAIL_FE" -ne 0 ] && FAIL=1
[ "$FAIL_ARCH" -ne 0 ] && FAIL=1
[ "$FAIL_CAP" -ne 0 ] && FAIL=1
[ "$FAIL_EV" -ne 0 ] && FAIL=1
[ "$FAIL_UNDEF" -ne 0 ] && FAIL=1
[ "$FAIL_RULE" -ne 0 ] && FAIL=1
[ "$FAIL_LADDER" -ne 0 ] && FAIL=1
# O2: only fail the guard when strict mode is explicitly enabled
[ "${AIPLAT_YAML_DRIFT_STRICT:-}" = "1" ] && [ "$FAIL_YAML_DRIFT" -ne 0 ] && FAIL=1
# Norm drift: default STRICT; set AIPLAT_NORM_GUARD_DRIFT_STRICT=0 to warn-only
if [ "${AIPLAT_NORM_GUARD_DRIFT_STRICT:-1}" != "0" ]; then
  [ "$FAIL_NORM_DRIFT" -ne 0 ] && FAIL=1
fi

# ── §0.4b: 证据树落盘（HarnessEval Evidence Tree 借鉴——层级化证据 + known_gaps） ──
# 由 AIPLAT_EVIDENCE_TREE_OUT 环境变量启用；默认关闭，不影响现有门禁行为。
# 产物：{case_id, verdict, branches→sub_branches→evidence(route_reason), known_gaps}
if [ -n "${AIPLAT_EVIDENCE_TREE_OUT:-}" ]; then
    mkdir -p "$(dirname "$AIPLAT_EVIDENCE_TREE_OUT")" 2>/dev/null || true
    python3 scripts/verify_claude_md_evidence.py --tree --out "$AIPLAT_EVIDENCE_TREE_OUT" >/dev/null 2>&1 || true
    echo "  → evidence tree: $AIPLAT_EVIDENCE_TREE_OUT"
fi

# ══════════════════════════════════════════════════════════════
# Phase 2 — parallel secondary checks (CI: run this separately)
# Full guard mode runs Phase 1 only; Phase 2 runs as CI job.
# In --quick mode, run lightweight Phase 2 checks.
# ══════════════════════════════════════════════════════════════
echo ""; sep; echo "  PHASE 2: secondary guards"; sep

if $QUICK_MODE; then
    TMPDIR="${TMPDIR:-/tmp}/arch_guard_$$"
    mkdir -p "$TMPDIR"
    _launch() { local label="$1" outfile="$2"; shift 2; echo "  → $label (bg)"; "$@" > "$outfile" 2>&1 & _fast_pids+=($!); }
    _fast_pids=()
    _launch "frontmatter" "$TMPDIR/frontmatter.log" "$GP_PY" scripts/validate_frontmatter.py --quick
    echo "  → doc-sync skipped in --quick (pre-commit / CI 已跑 verify_doc_sync.sh；禁止再套一层 || true 假绿)"
    echo "  Waiting for ${#_fast_pids[@]} checks..."
    for _pid in "${_fast_pids[@]}"; do
      if ! wait "$_pid"; then
        echo "  ❌ Phase 2 frontmatter exited non-zero"
        FAIL=1
      fi
    done
    rm -rf "$TMPDIR"
else
    echo "  SKIP: Phase 2 runs as separate CI job (use --quick for fast pre-commit checks)"
fi



# ══════════════════════════════════════════════════════════════
# Phase 3: Engine layer agnostic checks
# ══════════════════════════════════════════════════════════════
echo ""; sep; echo "  PHASE 3: engine agnostic"; sep

# ── §77-79: Legacy known-list checks (WARNING only — superseded by principle-based) ──
echo -n "§77 (legacy): known artifact key tuples: "
count=$(grep -rn '"architecture".*"code".*"test_report"\|state\.get("architecture"\|state\.get("code"\|state\.get("test_report"' aiPlat-core/core/harness/execution/ --include='*.py' 2>/dev/null | grep -v '_run_stage_skill\|#\|test_\|snapshot' | wc -l | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "⚠️ $count (warning — known patterns, §79b covers new keys)"; else echo "✅"; fi

echo -n "§79 (legacy): known skill name hardcodes: "
count=$(grep -c '"architecture_design"\|"code_generation"\|"test_case_generation"' aiPlat-core/core/harness/execution/pipeline_engine.py 2>/dev/null | tr -d '\n' | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "⚠️ $count (warning — known patterns)"; else echo "✅"; fi

# ── §79b: PRINCIPLE-BASED — state key baseline (ERROR level) ──
echo -n "§79b: engine state key baseline: "
BASELINE="$(dirname "$0")/baselines/engine_state_keys.txt"
if [ -f "$BASELINE" ]; then
    NEW_KEYS=$(python3 -c "
import re, os
with open('$BASELINE') as f:
    allowed = {l.split('|')[0] for l in f if l.strip() and not l.startswith('#')}
found = set()
for root, dirs, files in os.walk('aiPlat-core/core/harness/execution/'):
    for fname in files:
        if fname.endswith('.py'):
            t = open(os.path.join(root,fname)).read()
            for m in re.finditer(r'state\[.\''(\w+)\''.]\1', t): found.add(m.group(1))
            for m in re.finditer(r'state\.get\(.\''(\w+)\''.\1', t): found.add(m.group(1))
new = found - allowed
for k in sorted(new):
    print(k)
" 2>/dev/null)
    _ncount=$(echo "$NEW_KEYS" | grep -c . 2>/dev/null || echo 0)
    if [ "$_ncount" -gt 0 ] 2>/dev/null; then
        echo "❌ $_ncount new key(s)"
        echo "$NEW_KEYS"
        echo "   → Add to baselines/engine_state_keys.txt (DEBT) or remove from engine"
        FAIL=1
    else echo "✅"; fi
else echo "⚠️ baseline file not found"; fi

# ── §78b: PRINCIPLE-BASED — any CJK text in engine (not just 4 prefixes) ──
echo -n "§78b: CJK characters in engine: "
CJK_COUNT=$(python3 -c "
import ast, os
found = set()

def _doc_lines(tree):
    lines = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not node.body:
            continue
        first = node.body[0]
        if not isinstance(first, ast.Expr):
            continue
        val = first.value
        doc = None
        if isinstance(val, ast.Constant) and isinstance(val.value, str):
            doc = val
        else:
            ast_str = getattr(ast, 'Str', None)
            if ast_str is not None and isinstance(val, ast_str):
                doc = val
        if doc is None:
            continue
        start = getattr(first, 'lineno', None) or getattr(doc, 'lineno', None)
        end = getattr(first, 'end_lineno', None) or getattr(doc, 'end_lineno', None) or start
        if start:
            lines.update(range(start, (end or start) + 1))
    return lines

for root, dirs, files in os.walk('aiPlat-core/core/harness/execution/'):
    for fname in sorted(files):
        if not fname.endswith('.py'): continue
        fpath = os.path.join(root, fname)
        # Skip algorithm definitions (conf data, not engine code)
        if 'algorithm_node' in fname: continue
        # Skip simulation.py — CJK is in docstrings only (module documentation)
        if 'simulation' in fname: continue
        # Skip prd_quality_gate.py — pack interpreter must match Chinese PRD prose / render templates
        if 'prd_quality_gate' in fname: continue
        # Skip factory prompt/sanitize injectors — emit Chinese UI/skill contract text by design
        if 'factory_artifact_sanitize' in fname: continue
        if 'app_page_skill_inject' in fname: continue
        if 'factory_fix_plan' in fname: continue
        if 'prd_markdown' in fname: continue
        # Skip true_test_plain.py — 测真大白话人话翻译，中文 UI 文案属设计意图
        if 'true_test_plain' in fname: continue
        try:
            src = open(fpath, errors='ignore').read()
            tree = ast.parse(src)
        except SyntaxError:
            continue
        skip = _doc_lines(tree)
        for i, line in enumerate(src.splitlines(), 1):
            if i in skip:
                continue
            stripped = line.strip()
            if not stripped or stripped.startswith('#'): continue
            hash_idx = stripped.find('#')
            if hash_idx > 0:
                before = stripped[:hash_idx]
                if before.count('\"') % 2 == 0 and before.count(\"'\") % 2 == 0:
                    stripped = before.strip()
                    if not stripped:
                        continue
            if 'prompt_loader' in stripped or '_sync_resolve' in stripped: continue
            if 'from ' in stripped and 'import ' in stripped: continue
            # Skip string literals that are pure data (inside JSON/dict values, not code logic)
            if stripped.startswith(('\"', \"'\")) and ':' in stripped and len(stripped) < 200: continue
            has_cjk = any('\u4e00' <= ch <= '\u9fff' or '\u3040' <= ch <= '\u309f' for ch in stripped)
            if has_cjk:
                found.add(f'{os.path.relpath(fpath)}:{i}')
lines = sorted(found)
for l in lines[:15]: print(l)
if len(lines) > 15: print(f'... and {len(lines)-15} more')
" 2>/dev/null)
_CJK_COUNT=$(echo "$CJK_COUNT" | grep -c . 2>/dev/null || echo 0)
if [ "$_CJK_COUNT" -gt 0 ] 2>/dev/null; then
    echo "❌ $_CJK_COUNT line(s) with CJK"
    echo "$CJK_COUNT"
    echo "   → Move to prompt_loader.py or SKILL.md (not inline in engine)"
    FAIL=1
else echo "✅"; fi


# ══════════════════════════════════════════════════════════════
# Phase 4: Core genericity — no domain knowledge leaks
# ══════════════════════════════════════════════════════════════
echo ""; sep; echo "  PHASE 4: core genericity"; sep

# ── §80b: PRINCIPLE-BASED — any domain-name-like string (xxx-yyy pattern) in core/harness ──
echo -n "§80b: domain-name strings in harness: "
DOMAIN_STR=$(python3 -c "
import os, re
found = set()
excl_files = {'domain_router.py','ontology_loader.py','prompt_loader.py','ontology_validator.py',
              'ontology_branch.py','builtin_handlers.py','builtin_actions.py'}
excl_dirs = {'tests','__pycache__'}
for root, dirs, files in os.walk('aiPlat-core/core/harness/'):
    dirs[:] = [d for d in dirs if d not in excl_dirs]
    for fname in files:
        if not fname.endswith('.py') or fname in excl_files: continue
        for i, line in enumerate(open(os.path.join(root,fname)), 1):
            s = line.strip()
            if not s or s.startswith('#'): continue
            # Match \"xxx-yyy\" or 'xxx-yyy' patterns (domain-id convention)
            for m in re.finditer(r'['\"](\w{2,}-\w{2,})['\"]', s):
                val = m.group(1)
                if val not in ('__main__','no-verify','set-env','multi-agent'):  # generic exceptions
                    found.add(f'{os.path.relpath(os.path.join(root,fname))}:{i}  {val}')
lines = sorted(found)
for l in lines[:15]: print(l)
if len(lines) > 15: print(f'... and {len(lines)-15} more')
" 2>/dev/null)
_HARNESS_DS=$(echo "$DOMAIN_STR" | grep -c . 2>/dev/null || echo 0)
if [ "$_HARNESS_DS" -gt 0 ] 2>/dev/null; then
    echo "❌ $_HARNESS_DS domain-name string(s)"
    echo "$DOMAIN_STR"
    echo "   → Move to YAML config or ~/.aiplat/ domain files. Not in core/harness/."
    FAIL=1
else echo "✅"; fi

# ── §80 (legacy): known domain IDs — WARNING only ──
echo -n "§80 (legacy): known domain IDs: "
count=$(grep -rn '"fde-delivery"\|"lock-service"\|"bell-consulting"\|"bell-data-cloud"\|"bell-healthcare"\|"bell-global"\|"enterprise-terms"' aiPlat-core/core/harness/ --include='*.py' 2>/dev/null | grep -v '#\|test_\|builtin_handlers\|builtin_actions\|domain_router\|ontology_loader\|_scan_domain\|_DOMAIN_PROMPT_DEFAULTS\|prompt_loader.py\|ontology_branch.py\|ontology_validator.py' | wc -l | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "⚠️ $count (warning — known patterns, §80b covers new)"; else echo "✅"; fi

# ── §85b: PRINCIPLE-BASED — any *_agent string in engine files ──
echo -n "§85b: agent name strings in engine: "
AGENT_STR=$(python3 -c "
import os, re
found = set()
for root, dirs, files in os.walk('aiPlat-core/core/harness/execution/'):
    dirs[:] = [d for d in dirs if d not in ('__pycache__',)]
    for fname in files:
        if not fname.endswith('.py'): continue
        for i, line in enumerate(open(os.path.join(root,fname)), 1):
            s = line.strip()
            if not s or s.startswith('#'): continue
            # Match quoted strings ending with _agent (agent name convention)
            for m in re.finditer(r'['\"](\w+_agent)['\"]', s):
                val = m.group(1)
                # Exclude references to generic pipeline config fields (not string checks)
                if 'getattr' in s and 'agent_id' in s: continue
                if 'agent_id' in s and val == 'agent_id': continue
                found.add(f'{os.path.relpath(os.path.join(root,fname))}:{i}  \"{val}\"')
lines = sorted(found)
for l in lines[:15]: print(l)
if len(lines) > 15: print(f'... and {len(lines)-15} more')
" 2>/dev/null)
_AGENT_STR=$(echo "$AGENT_STR" | grep -c . 2>/dev/null || echo 0)
if [ "$_AGENT_STR" -gt 0 ] 2>/dev/null; then
    echo "❌ $_AGENT_STR agent name string(s)"
    echo "$AGENT_STR"
    echo "   → Engine must not know specific agent names. Use stage.agent_id or config field."
    FAIL=1
else echo "✅"; fi

# ── §85 (legacy): known agent names — WARNING only ──  
echo -n "§85 (legacy): known agent names: "
count=$(grep -c 'architect_agent\|programmer_agent\|qa_agent' aiPlat-core/core/harness/execution/team_planner.py 2>/dev/null | tr -d '\n' | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "⚠️ $count (warning — known patterns, §85b covers new)"; else echo "✅"; fi

# ── §81-84, §86-88: Remaining known-list checks (kept as-is, narrow scope) ──

# §81: Hardcoded domain-specific class names in core routers
echo -n "§81: domain class name hardcodes in routers: "
count=$(grep -rn '"DiagnosisSession"\|"DeliveryAction"\|"Term"' aiPlat-core/core/api/routers/system.py 2>/dev/null | wc -l | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "❌ $count"; grep -rn '"DiagnosisSession"\|"DeliveryAction"\|"Term"' aiPlat-core/core/api/routers/system.py 2>/dev/null; FAIL=1; else echo "✅"; fi

# §82: Business-domain actions in builtin_actions (should be in YAML)
echo -n "§82: business actions in builtin code: "
count=$(grep -cn 'domain_id="fde-delivery"\|domain_id="lock-service"\|domain_id="bell-' aiPlat-core/core/harness/ontology_engine/builtin_actions.py 2>/dev/null | tr -d '\n' | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "❌ $count"; grep -n 'domain_id="fde-delivery"\|domain_id="lock-service"\|domain_id="bell-' aiPlat-core/core/harness/ontology_engine/builtin_actions.py 2>/dev/null; FAIL=1; else echo "✅"; fi

# §83: Business keywords in core ingestion filter
echo -n "§83: business keywords in ingestion: "
count=$(grep -cn '审核路径\|七步周天\|认知同化' aiPlat-core/core/apps/evaluation/conversation_ingestor.py 2>/dev/null | tr -d '\n' | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "❌ $count"; grep -n '审核路径\|七步周天\|认知同化' aiPlat-core/core/apps/evaluation/conversation_ingestor.py 2>/dev/null; FAIL=1; else echo "✅"; fi

# §84: Hardcoded cross-domain seed data in resolver
echo -n "§84: cross-domain seed data: "
count=$(grep -cn '"lock-service".*"fde-delivery"\|"客户现场".*"客户"' aiPlat-core/core/apps/evaluation/resolver.py 2>/dev/null | tr -d '\n' | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "❌ $count"; grep -n '"lock-service".*"fde-delivery"\|"客户现场".*"客户"' aiPlat-core/core/apps/evaluation/resolver.py 2>/dev/null; FAIL=1; else echo "✅"; fi

# §85: Default team stages with business assumptions
echo -n "§85: default team stages: "
count=$(grep -c 'architect_agent\|programmer_agent\|qa_agent' aiPlat-core/core/harness/execution/team_planner.py 2>/dev/null | tr -d '\n' | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "❌ $count"; grep -n 'architect_agent\|programmer_agent\|qa_agent' aiPlat-core/core/harness/execution/team_planner.py 2>/dev/null; FAIL=1; else echo "✅"; fi

# §86: prompt_loader hardcoded _register for domain/agent prompts
echo -n "§86: hardcoded domain-prompt registrations: "
count=$(grep -c '_register("domain-prompt-' aiPlat-core/core/harness/utils/prompt_loader.py 2>/dev/null | tr -d '\n' | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "❌ $count"; grep -n '_register("domain-prompt-' aiPlat-core/core/harness/utils/prompt_loader.py 2>/dev/null; FAIL=1; else echo "✅"; fi

# §87: prompt_loader hardcoded agent SOP registrations
echo -n "§87: hardcoded agent SOP registrations: "
count=$(grep -c '_register("agent-pm_agent"\|_register("agent-architect_agent"\|_register("agent-programmer_agent"' aiPlat-core/core/harness/utils/prompt_loader.py 2>/dev/null | tr -d '\n' | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "❌ $count"; grep -n '_register("agent-pm_agent"\|_register("agent-architect_agent"\|_register("agent-programmer_agent"' aiPlat-core/core/harness/utils/prompt_loader.py 2>/dev/null; FAIL=1; else echo "✅"; fi

# §88: Hardcoded GraphIndex.load in builtin_handlers
echo -n "§88: hardcoded domain in handlers: "
count=$(grep -c 'GraphIndex.load("' aiPlat-core/core/harness/ontology_engine/builtin_handlers.py 2>/dev/null | tr -d '\n' | tr -d ' ')
if [ "$count" -gt 0 ] 2>/dev/null; then echo "❌ $count"; grep -n 'GraphIndex.load("' aiPlat-core/core/harness/ontology_engine/builtin_handlers.py 2>/dev/null; FAIL=1; else echo "✅"; fi

# ── PHASE 5.5: Process compliance checks ────────────────────────────
echo ""; sep; echo "  PHASE 5.5: compliance"; sep

# §89: --no-verify usage audit (detect bypasses of pre-commit hook)
# 为什么：勿把 "merge" 算进去——会把近 20 条 merge 误报成 bypass，刷屏且无信号。
echo -n "§89: --no-verify commits (last 20): "
if command -v git >/dev/null 2>&1; then
    NVS=$(git log --oneline -20 --grep='--no-verify' 2>/dev/null | wc -l | tr -d ' ')
    if [ "$NVS" -gt 0 ] 2>/dev/null; then
        echo "⚠️ $NVS (warning only — some commits bypassed pre-commit)"
        # Write audit entry
        AUDIT_LOG="${AIPLAT_HOME:-$HOME/.aiplat}/audit/no_verify_log.txt"
        mkdir -p "$(dirname "$AUDIT_LOG")" 2>/dev/null
        echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] §89: $NVS no-verify commits detected in last 20" >> "$AUDIT_LOG" 2>/dev/null || true
    else
        echo "✅"
    fi
else echo "⚠️ git not available"; fi

# §90: Engine guard pre-commit hook is installed (skip in CI — hooks are local-dev)
# Prefer thin wrapper → scripts/pre-commit-hook.sh (calls pre-commit-engine-guard).
echo -n "§90: engine pre-commit hook installed: "
if [ "${CI:-}" = "true" ] || [ "${GITHUB_ACTIONS:-}" = "true" ]; then
    echo "✅ (CI — local hook not required)"
elif [ -f ".git/hooks/pre-commit" ] && grep -qE "pre-commit-hook\.sh|pre-commit-engine-guard" .git/hooks/pre-commit 2>/dev/null; then
    echo "✅"
elif [ -f ".husky/pre-commit" ] && grep -qE "pre-commit-hook\.sh|pre-commit-engine-guard" .husky/pre-commit 2>/dev/null; then
    echo "✅"
else
    echo "❌ not installed"
    echo "   Install: bash scripts/install_git_hooks.sh"
    FAIL=1
fi

# §91: Engine LLM bypass allowlist (A2 / CLAUDE.md §8b)
# Per-call `# bypass-ok: <id>` must match scripts/baselines/pipeline_llm_bypass_allowlist.yaml.
# Stronger than method-name exceptions: new calls need both annotation + allowlist entry.
echo -n "§91: engine bypass compliance: "
if python3 scripts/check_pipeline_llm_bypass.py --ci >/tmp/aiplat_bypass_s91.txt 2>&1; then
    echo "✅"
else
    echo "❌"
    cat /tmp/aiplat_bypass_s91.txt 2>/dev/null | tail -20
    echo "   CLAUDE.md §8b: new sys_llm_generate must prove StageRunner/Skill infeasible,"
    echo "   then add # bypass-ok: <id> + scripts/baselines/pipeline_llm_bypass_allowlist.yaml entry"
    echo "   Run: python3 scripts/check_pipeline_llm_bypass.py --inventory"
    FAIL=1
fi

# §91d: Session progress write facade (Phase B6)
# Positional PipelineRunStore.append_run_event outside session_events must be allowlisted.
echo -n "§91d: session progress bypass: "
if python3 scripts/check_session_progress_bypass.py --ci >/tmp/aiplat_bypass_s91d.txt 2>&1; then
    echo "✅"
else
    echo "❌"
    cat /tmp/aiplat_bypass_s91d.txt 2>/dev/null | tail -20
    echo "   Phase B: progress writes via emit_session_event; or # progress-bypass-ok + allowlist"
    echo "   Run: python3 scripts/check_session_progress_bypass.py --inventory"
    FAIL=1
fi

# §91e: Exec isolation bypass (Phase C5 option ②)
# New os_sandbox imports / docker|bwrap|sandbox-exec subprocess outside allowlist → fail.
echo -n "§91e: exec isolation bypass: "
if python3 scripts/check_exec_isolation_bypass.py --ci >/tmp/aiplat_bypass_s91e.txt 2>&1; then
    echo "✅"
else
    echo "❌"
    cat /tmp/aiplat_bypass_s91e.txt 2>/dev/null | tail -20
    echo "   Phase C5: route via infra.exec or # exec-bypass-ok + allowlist"
    echo "   Run: python3 scripts/check_exec_isolation_bypass.py --inventory"
    FAIL=1
fi

# §91f: F4 layer guards (infra↛harness; core model-lib ratchet)
echo -n "§91f: F4 layer guards: "
if python3 scripts/check_f4_layer_guards.py >/tmp/aiplat_f4_s91f.txt 2>&1; then
    echo "✅"
else
    echo "❌"
    cat /tmp/aiplat_f4_s91f.txt 2>/dev/null | tail -20
    echo "   F4: move model loads to infra.llm.local_* or update permanent baseline with review"
    FAIL=1
fi

# §91g: Q6 legacy get_exec_driver caller ratchet (forbid new production callers)
echo -n "§91g: legacy exec driver callers: "
if python3 scripts/check_legacy_exec_drivers.py >/tmp/aiplat_legacy_s91g.txt 2>&1; then
    echo "✅"
else
    echo "❌"
    cat /tmp/aiplat_legacy_s91g.txt 2>/dev/null | tail -20
    echo "   Q6: prefer infra.exec; do not add get_exec_driver callers without baseline review"
    FAIL=1
fi

# §91h: F1/Q3 residual meter (informational; --fail-on-unlisted only blocks new unlisted pkgs)
echo -n "§91h: F1 harness residual meter: "
if python3 scripts/check_f1_harness_residual.py --fail-on-unlisted >/tmp/aiplat_f1_s91h.txt 2>&1; then
    echo "✅"
    tail -1 /tmp/aiplat_f1_s91h.txt 2>/dev/null
else
    echo "❌"
    cat /tmp/aiplat_f1_s91h.txt 2>/dev/null | tail -20
    echo "   Q3: register new harness top-level pkgs in harness-f1-allowlist.yaml"
    FAIL=1
fi

# §91i: Q4 resume_from_checkpoint must go through session_events.resume_session
echo -n "§91i: resume_from_checkpoint bypass: "
if python3 scripts/check_resume_from_checkpoint_bypass.py >/tmp/aiplat_resume_s91i.txt 2>&1; then
    echo "✅"
else
    echo "❌"
    cat /tmp/aiplat_resume_s91i.txt 2>/dev/null | tail -20
    echo "   Q4: call resume_session — do not invoke resume_from_checkpoint outside session_events"
    FAIL=1
fi

# §91b: Team seed routing_mode must stay static unless # routing-ok (W5)
echo -n "§91b: team routing_mode seeds: "
if python3 scripts/check_team_routing_mode.py --ci >/tmp/aiplat_routing_s91b.txt 2>&1; then
    echo "✅"
else
    echo "❌"
    cat /tmp/aiplat_routing_s91b.txt 2>/dev/null | tail -15
    echo "   W5: set routing_mode=static or add # routing-ok: <reason> above the field"
    FAIL=1
fi

# §91c: User-facing Q&A retrieval must use CRAG (W4)
echo -n "§91c: retrieval entrypoints (CRAG): "
if python3 scripts/check_retrieval_entrypoints.py --ci >/tmp/aiplat_retrieval_s91c.txt 2>&1; then
    echo "✅"
else
    echo "❌"
    cat /tmp/aiplat_retrieval_s91c.txt 2>/dev/null | tail -15
    echo "   W4: use kb_qa_retrieve / sys_crag_retrieve (GraphRAG is L0 inside CRAG)"
    FAIL=1
fi

# §92: Platform → Core layer violation detection
# Platform MUST NOT import core.harness.execution.* or core.harness.engine.*
# Pipeline execution should be delegated via Core API, not direct instantiation.
echo -n "§92: platform→core boundary: "
VIOLATIONS=$(grep -rEn "from core\.harness\.execution\.(pipeline_engine|engine)\b|from core\.harness\.execution import.*PipelineEngine|import.*core\.harness\.execution\.(pipeline_engine|engine)" \
    aiPlat-platform/ --include="*.py" 2>/dev/null | grep -v "# noqa:" | grep -v __pycache__ | grep -v "pipeline_orchestrator_client" | wc -l | tr -d ' ')
if [ "${VIOLATIONS:-0}" -gt 0 ] 2>/dev/null; then
    echo "❌ ${VIOLATIONS} violation(s)"
    grep -rEn "from core\.harness\.execution\.(pipeline_engine|engine)\b|from core\.harness\.execution import.*PipelineEngine" \
        aiPlat-platform/ --include="*.py" 2>/dev/null | grep -v "# noqa:" | grep -v __pycache__ | grep -v "pipeline_orchestrator_client"
    echo "   Fix: Use PipelineOrchestratorClient → Core HTTP API, not direct import"
    FAIL=1
else
    echo "✅"
fi

# §93: Service class size gate — prevent God Objects
# Any service class >1000 lines triggers ERROR (must be refactored)
echo -n "§93: service class size gate: "
OVERSIZED=$(python3 -c "
import ast, sys, os
oversized = []
for root, dirs, files in os.walk('aiPlat-platform'):
    dirs[:] = [d for d in dirs if d not in ('__pycache__', '.git', 'node_modules')]
    for f in files:
        if not f.endswith('.py'): continue
        path = os.path.join(root, f)
        try:
            with open(path) as fh:
                content = fh.read()
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    end = node.end_lineno if hasattr(node, 'end_lineno') else node.lineno
                    size = end - node.lineno + 1
                    if size > 1000:
                        oversized.append(f'{path}:{node.lineno} {node.name} ({size} lines)')
        except Exception:
            pass
for o in oversized:
    print(o)
print(len(oversized))
" 2>/dev/null)
if [ "${OVERSIZED:-0}" -gt 0 ] 2>/dev/null; then
    echo "⚠️  ${OVERSIZED} class(es) over 1000 lines"
    echo "   Consider splitting large service classes (God Object anti-pattern)"
    echo "   CLAUDE.md §5.30 Rule 2: Prefer composition over monolithic classes"
else
    echo "✅"
fi

# ── §94b: BOUNDARY.yaml 全量目录审计（roadmap Phase 0.3 闭环, 2026-08-25） ──
# core/harness 下每个一级子目录必须有 BOUNDARY.yaml（声明 layer + 依赖方向 + known_debt）。
echo -n "§94b: BOUNDARY.yaml 目录覆盖: "
_BOUNDARY_MISSING=$(for d in aiPlat-core/core/harness/*/; do
    base=$(basename "$d")
    [ "$base" = "__pycache__" ] && continue
    [ -f "$d/BOUNDARY.yaml" ] || echo "$base"
done)
if [ -n "$_BOUNDARY_MISSING" ]; then
    echo "❌ 缺 BOUNDARY.yaml 的目录:"
    echo "$_BOUNDARY_MISSING" | sed 's/^/     /'
    echo "   → 每个 harness 一级子目录必须声明 BOUNDARY.yaml（layer/rationale/known_debt）"
    FAIL=1
else
    echo "✅"
fi

# ── §95: 生成物 conformance 契约自举校验（SBA 借鉴, 2026-08-26） ──
# 校验器对真实生成物基线（frozen fixture）必须保持"旧格式必拒"——防 conformance
# 契约被改弱后静默放行不合格生成物（校验器自指守卫）。
echo -n "§95: 生成物 conformance 契约有效性: "
_CONF_RESULT=$(python3 -c "
import importlib.util, sys
from pathlib import Path
sys.path.insert(0, str(Path('aiPlat-core').resolve()))
spec = importlib.util.spec_from_file_location(
    'gc', 'aiPlat-platform/builder/generated_conformance.py')
gc = importlib.util.module_from_spec(spec); spec.loader.exec_module(gc)
base = 'aiPlat-platform/tests/fixtures/generated'
legacy_skill = gc.validate_file(f'{base}/video_sense_legacy_skill.md', 'skill')
legacy_agent = gc.validate_file(f'{base}/video_sense_legacy_agent.md', 'agent')
problems = []
if not legacy_skill:
    problems.append('legacy SKILL 应被拒却通过（契约被改弱？）')
if not legacy_agent:
    problems.append('legacy AGENT 应被拒却通过（契约被改弱？）')
print('; '.join(problems) if problems else 'OK')
" 2>&1)
if [ "$_CONF_RESULT" = "OK" ]; then
    echo "✅"
else
    echo "❌ $_CONF_RESULT"
    FAIL=1
fi

# ── §96: workspace agent 符合度 ratchet（2026-08-26） ──
# 校验 ~/.aiplat/agents/*/AGENT.md（行数≤100/交接5字段/无model硬编码/输出格式归属 SKILL.md）。
# ratchet 模式：存量违规入基线容忍，新增违规阻断（同 ruff F821 先例）——推动逐步治理。
echo -n "§96: workspace agent 符合度: "
_NEW_AGENT=$(python3 -c "
import importlib.util, json, sys
from pathlib import Path
sys.path.insert(0, str(Path('aiPlat-core').resolve()))
spec = importlib.util.spec_from_file_location('ac', 'aiPlat-platform/builder/agent_conformance.py')
ac = importlib.util.module_from_spec(spec); spec.loader.exec_module(ac)
cur = ac.validate_agents_dir()
base = ac.load_baseline()
diff = ac.ratchet_diff(cur, base)
print(json.dumps(diff, ensure_ascii=False))
" 2>&1)
if [ "$_NEW_AGENT" = "{}" ]; then
    echo "✅"
else
    echo "❌ 新增违规: $_NEW_AGENT"
    echo "   → 修复新增违规；批量治理后运行: python3 -c \"import importlib.util; s=importlib.util.spec_from_file_location('ac','aiPlat-platform/builder/agent_conformance.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); m.save_baseline(m.validate_agents_dir())\" 更新基线"
    FAIL=1
fi

# ── §97: 平台能力生成物适用性（2026-08-27，防平台-产物脱节） ──
# 每个 governance 能力模块必须：① CAPABILITIES 有条目 ② 条目含"生成物"适用性评估声明。
echo -n "§97: 生成物适用性评估: "
if python3 scripts/check_generated_artifact_wiring.py >/dev/null 2>&1; then
    echo "✅"
else
    echo "❌ 存在 governance 模块缺 CAPABILITIES 条目或「生成物」适用性标注"
    echo "   Run: python3 scripts/check_generated_artifact_wiring.py 查看详情"
    FAIL=1
fi

# ── §98: Asset COMPAT gates（Phase D wrap / clause 85）──
# discovery hot-load + listing gate + sys_tool/sys_skill schedulable hard gates
echo -n "§98: asset compat gates: "
if python3 scripts/check_asset_compat_gates.py --ci >/dev/null 2>&1; then
    echo "✅"
else
    echo "❌ COMPAT discovery/listing/syscall gates missing or regresssed"
    echo "   Run: python3 scripts/check_asset_compat_gates.py --ci"
    FAIL=1
fi

# ── §98f: 能力资产统一生命周期守卫（P5）──
# deploy 禁静默写工作区；可绑投影禁第二套存在性；执行 not found ≠ 生成触发器；
# Harness 禁 Path0 Skill 实名字面量（须 factory_skill_policy + roles）
echo -n "§98f: capability-asset lifecycle gates: "
if python3 scripts/check_capability_asset_lifecycle_gates.py --ci >/dev/null 2>&1; then
    echo "✅"
else
    echo "❌ deploy/存在性/codegen/Path0实名/skill-policy 守卫失败"
    echo "   Run: python3 scripts/check_capability_asset_lifecycle_gates.py --ci"
    FAIL=1
fi

# ── §98g: Harness 媒体垂直包债务 ratchet（冻新增；立约 harness-media-pack-decouple）──
echo -n "§98g: harness media-pack debt ratchet: "
if python3 scripts/check_harness_media_pack_debt.py --ci >/dev/null 2>&1; then
    echo "✅"
else
    echo "❌ harness 媒体垂直债务新增（只降不升）"
    echo "   Run: python3 scripts/check_harness_media_pack_debt.py --ci"
    echo "   SSOT: docs/architecture/plans/harness-media-pack-decouple.md"
    FAIL=1
fi

# ── §98h: F2 shim 退役登记 + 禁止 Compat 叶 shim 复活 ──
echo -n "§98h: shim retire registry + no Compat resurrect: "
if python3 scripts/check_shim_retire_registry.py >/tmp/aiplat_shim_retire.txt 2>&1; then
    echo "✅"
else
    echo "❌ shim 登记表或 Compat 叶 shim 复活"
    echo "   Run: python3 scripts/check_shim_retire_registry.py"
    head -20 /tmp/aiplat_shim_retire.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §100: 层出生 ratchet（禁止 harness/infra/engine 新增应用包或往错放包加文件）──
echo -n "§100: layer birth (no new apps in kernel trees): "
if python3 scripts/check_layer_birth.py >/tmp/aiplat_layer_birth.txt 2>&1; then
    echo "✅"
else
    echo "❌ 内核树出现未白名单顶层包，或冻结的错放包新增了文件"
    echo "   Run: python3 scripts/check_layer_birth.py"
    echo "   有产品名 → apps.yaml + core/apps/{id}；确属内核 → 改 layer_birth_allowlist.yaml + ADR"
    head -20 /tmp/aiplat_layer_birth.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §101: 小朱 A0 金标口令对照（观察期证据；不宣称可删委托壳）──
echo -n "§101: xiaozhu A0 golden utterance parity: "
if python3 scripts/verify_xiaozhu_a0_parity.py >/tmp/aiplat_xiaozhu_a0.txt 2>&1; then
    echo "✅"
else
    echo "❌ 金标口令未全部命中 command_id"
    echo "   Run: python3 scripts/verify_xiaozhu_a0_parity.py"
    head -20 /tmp/aiplat_xiaozhu_a0.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §102: 画布 howto / 名词表答法包已退役（DOM + pageData 短实况 + 知识层）──
echo "§102: xiaozhu canvas howto SSOT retired (skip)"

# ── §102b: pageData 形状（禁止 PreferredPath / *HowTo / guideGlossary 塞进 reportPageData）──
echo -n "§102b: pageData boundary: "
if python3 scripts/check_pagedata_boundary.py >/tmp/aiplat_pagedata_boundary.txt 2>&1; then
    echo "✅"
else
    echo "❌ pageData 可疑键名（路径说明书/非画布 HowTo）"
    echo "   Run: python3 scripts/check_pagedata_boundary.py"
    head -20 /tmp/aiplat_pagedata_boundary.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §102c: 小朱答法来源（compose 特例 ratchet / 热路径 DOM / 禁 CAPABILITIES 默灌 / glossary howto）──
echo -n "§102c: xiaozhu answer sources: "
if python3 scripts/check_xiaozhu_answer_sources.py >/tmp/aiplat_xiaozhu_sources.txt 2>&1; then
    echo "✅"
else
    echo "❌ compose/glossary/知识灌装 ratchet 失败"
    echo "   Run: python3 scripts/check_xiaozhu_answer_sources.py"
    head -20 /tmp/aiplat_xiaozhu_sources.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §98d: 小朱管道须走 prompt_loader(dh-*) + OS Envelope ContextBus（禁 service 内嵌角色 prompt）──
echo -n "§98d: digital_human prompt/context wiring: "
if python3 scripts/check_digital_human_prompt_wiring.py >/tmp/aiplat_dh_prompt_wiring.txt 2>&1; then
    echo "✅"
else
    echo "❌ 小朱旁路提示词工程或 ContextBus 信封"
    echo "   Run: python3 scripts/check_digital_human_prompt_wiring.py"
    echo "   Fix: templates → apps/digital_human/prompts/; hot path domain_context='' (OS Envelope)"
    head -20 /tmp/aiplat_dh_prompt_wiring.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §98e: OS Capability Envelope（矩阵审计 + apps 禁平行栈 / minimal 须理由）──
echo -n "§98e: OS capability envelope: "
if python3 scripts/check_os_envelope_audit.py >/tmp/aiplat_os_envelope_audit.txt 2>&1 \
   && python3 scripts/check_os_envelope_bypass.py >/tmp/aiplat_os_envelope_bypass.txt 2>&1; then
    echo "✅"
else
    echo "❌ OS 信封矩阵缺口或 apps 平行旁路 / minimal 无理由"
    echo "   Run: python3 scripts/check_os_envelope_audit.py"
    echo "   Run: python3 scripts/check_os_envelope_bypass.py"
    head -20 /tmp/aiplat_os_envelope_audit.txt 2>/dev/null | sed 's/^/   /'
    head -20 /tmp/aiplat_os_envelope_bypass.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §99: Python 可读性注释（全平台 docstring / Args / 为什么 / 禁废话）──
# 只检查触及的 .py（相对 main 的变更）；存量随改动面补齐。
echo -n "§99: python docstring readability: "
if python3 scripts/check_python_docstring_guard.py --changed >/tmp/aiplat_docstring_s99.txt 2>&1; then
    echo "✅"
else
    echo "❌ 触及的 .py 缺少模块/public docstring、Args、或「为什么」注释"
    echo "   Run: python3 scripts/check_python_docstring_guard.py --changed"
    head -20 /tmp/aiplat_docstring_s99.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §99b: 借口注释 / 过期 temporary-until ratchet（Lauren P2；保留契约 docstring）──
echo -n "§99b: excuse-comment ratchet: "
if python3 scripts/check_excuse_comments.py --check >/tmp/aiplat_excuse_s99b.txt 2>&1; then
    echo "✅"
else
    echo "❌ 新增借口注释或 temporary-until 已过期"
    echo "   Run: python3 scripts/check_excuse_comments.py --check"
    echo "   Fix root cause or excuse-ok: <reason≥15>; rebuild only after cleaning: --rebuild"
    head -20 /tmp/aiplat_excuse_s99b.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §99c: arch_guard message 须含「禁什么 + 走正路」（Lauren §4；存量基线 ratchet）──
echo -n "§99c: arch_guard message quality: "
if python3 scripts/check_arch_guard_messages.py --check >/tmp/aiplat_guard_msg_s99c.txt 2>&1; then
    echo "✅"
else
    echo "❌ 新增弱 message（缺正确路径指引）"
    echo "   Run: python3 scripts/check_arch_guard_messages.py --check"
    echo "   message ≥40 chars + 应/走/Use/via/CoreFacade/fix root/…; rebuild only after cleaning"
    head -20 /tmp/aiplat_guard_msg_s99c.txt 2>/dev/null | sed 's/^/   /'
    FAIL=1
fi

# ── §99d: 规范↔守卫漂移（默认 STRICT；AIPLAT_NORM_GUARD_DRIFT_STRICT=0 仅 WARNING）──
# map 全覆盖 + schema + legacy ratchet + inject；不自动增殖业务规则。
echo -n "§99d: norm↔guard drift: "
if python3 scripts/check_norm_guard_drift.py >/tmp/aiplat_norm_drift_s99d.txt 2>&1; then
    echo "✅"
else
    if [ "${AIPLAT_NORM_GUARD_DRIFT_STRICT:-1}" = "0" ]; then
        echo "⚠️ (warn-only; AIPLAT_NORM_GUARD_DRIFT_STRICT=0)"
    else
        echo "❌ drift findings (STRICT default; set =0 to warn-only)"
        FAIL=1
    fi
    echo "   Run: python3 scripts/check_norm_guard_drift.py"
    head -30 /tmp/aiplat_norm_drift_s99d.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99e: purpose_profiles 净增 ratchet（NORM-MODEL-002；默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_PURPOSE_PROFILES_STRICT=0 降 WARNING。
echo -n "§99e: purpose_profiles ratchet: "
if [ "${AIPLAT_PURPOSE_PROFILES_STRICT:-1}" != "0" ]; then
    if python3 scripts/check_purpose_profiles_ratchet.py --strict >/tmp/aiplat_purpose_ratchet.txt 2>&1; then
        echo "✅"
    else
        echo "❌ (STRICT)"
        FAIL=1
        head -20 /tmp/aiplat_purpose_ratchet.txt 2>/dev/null | sed 's/^/   /'
    fi
else
    python3 scripts/check_purpose_profiles_ratchet.py >/tmp/aiplat_purpose_ratchet.txt 2>&1 || true
    if grep -q '^WARNING:' /tmp/aiplat_purpose_ratchet.txt 2>/dev/null; then
        echo "⚠️ (warn-only; set AIPLAT_PURPOSE_PROFILES_STRICT=0 to warn-only)"
        head -20 /tmp/aiplat_purpose_ratchet.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
fi

# ── §99f: G5 CAPS↔registry 双写门（PR/分支相对 origin/main 硬拦）──
echo -n "§99f: dual capability register: "
_DUAL_BASE="${AIPLAT_DUAL_REGISTER_BASE:-origin/main}"
if python3 scripts/check_dual_capability_register.py --base "$_DUAL_BASE" >/tmp/aiplat_dual_cap.txt 2>&1; then
    echo "✅"
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_dual_cap.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99g: footprint ladder（NORM-COST-001；默认 STRICT）──
# Phase E：默认 STRICT（任一 zero-caller 硬拦）；AIPLAT_FOOTPRINT_STRICT=0 或 AIPLAT_FOOTPRINT_WARN_ONLY=1 降 WARNING。
echo -n "§99g: footprint ladder: "
_FP_BASE="${AIPLAT_FOOTPRINT_BASE:-origin/main}"
_FP_ARGS=(--base "$_FP_BASE")
if [ "${AIPLAT_FOOTPRINT_WARN_ONLY:-0}" = "1" ]; then
    _FP_ARGS+=(--warn-only)
elif [ "${AIPLAT_FOOTPRINT_STRICT:-1}" != "0" ]; then
    _FP_ARGS+=(--strict)
fi
if python3 scripts/check_footprint_ladder.py "${_FP_ARGS[@]}" >/tmp/aiplat_footprint.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_footprint.txt 2>/dev/null; then
        echo "⚠️ (1–3 zero-caller; set AIPLAT_FOOTPRINT_STRICT=0 to warn-only)"
        head -20 /tmp/aiplat_footprint.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_footprint.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99h: skip_claude_md allowlist（NORM-INJECT-001；默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_SKIP_CLAUDE_STRICT=0 降 WARNING。
echo -n "§99h: skip_claude_md allowlist: "
if [ "${AIPLAT_SKIP_CLAUDE_STRICT:-1}" != "0" ]; then
    _SK_CMD=(python3 scripts/check_skip_claude_md_allowlist.py --strict)
else
    _SK_CMD=(python3 scripts/check_skip_claude_md_allowlist.py)
fi
if "${_SK_CMD[@]}" >/tmp/aiplat_skip_claude.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_skip_claude.txt 2>/dev/null; then
        echo "⚠️ (extras outside allowlist; set AIPLAT_SKIP_CLAUDE_STRICT=0 to warn-only)"
        head -20 /tmp/aiplat_skip_claude.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_skip_claude.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99i: platform→CoreFacade 机械门（NORM-API-001；存量 0，默认硬拦）──
# AIPLAT_PLATFORM_FACADE_WARN_ONLY=1 → 仅 WARNING。
echo -n "§99i: platform→CoreFacade: "
if [ "${AIPLAT_PLATFORM_FACADE_WARN_ONLY:-0}" = "1" ]; then
    _PF_CMD=(python3 scripts/check_platform_corefacade.py --warn-only)
else
    _PF_CMD=(python3 scripts/check_platform_corefacade.py)
fi
if "${_PF_CMD[@]}" >/tmp/aiplat_platform_facade.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_platform_facade.txt 2>/dev/null; then
        echo "⚠️ (warn-only)"
        head -20 /tmp/aiplat_platform_facade.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_platform_facade.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99j: ReActLoop 实例化 allowlist（NORM-RUNTIME-002；默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_REACTLOOP_STRICT=0 降 WARNING。
echo -n "§99j: ReActLoop allowlist: "
if [ "${AIPLAT_REACTLOOP_STRICT:-1}" != "0" ]; then
    _RL_CMD=(python3 scripts/check_reactloop_allowlist.py --strict)
else
    _RL_CMD=(python3 scripts/check_reactloop_allowlist.py)
fi
if "${_RL_CMD[@]}" >/tmp/aiplat_reactloop.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_reactloop.txt 2>/dev/null; then
        echo "⚠️ (extras; set AIPLAT_REACTLOOP_STRICT=0 to warn-only)"
        head -20 /tmp/aiplat_reactloop.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_reactloop.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99k: PolicyGate 单次检查位点 allowlist（NORM-POLICY-001；默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_POLICY_SINGLE_STRICT=0 降 WARNING。
echo -n "§99k: policy single-check: "
if [ "${AIPLAT_POLICY_SINGLE_STRICT:-1}" != "0" ]; then
    _PS_CMD=(python3 scripts/check_policy_single_check.py --strict)
else
    _PS_CMD=(python3 scripts/check_policy_single_check.py)
fi
if "${_PS_CMD[@]}" >/tmp/aiplat_policy_single.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_policy_single.txt 2>/dev/null; then
        echo "⚠️ (extras; set AIPLAT_POLICY_SINGLE_STRICT=0 to warn-only)"
        head -20 /tmp/aiplat_policy_single.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_policy_single.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99l: workflow config.prompt 指纹（NORM-CONTENT-003；默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_WORKFLOW_PROMPT_STRICT=0 降 WARNING。
echo -n "§99l: workflow prompt fingerprint: "
if [ "${AIPLAT_WORKFLOW_PROMPT_STRICT:-1}" != "0" ]; then
    _WP_CMD=(python3 scripts/check_workflow_prompt_fingerprint.py --strict)
else
    _WP_CMD=(python3 scripts/check_workflow_prompt_fingerprint.py)
fi
if "${_WP_CMD[@]}" >/tmp/aiplat_workflow_prompt.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_workflow_prompt.txt 2>/dev/null; then
        echo "⚠️ (extras/dups; set AIPLAT_WORKFLOW_PROMPT_STRICT=0 to warn-only)"
        head -20 /tmp/aiplat_workflow_prompt.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_workflow_prompt.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99m: 管理端菜单平面（NORM-MGMT-001；默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_MGMT_MENU_STRICT=0 降 WARNING。
echo -n "§99m: mgmt menu plane: "
if [ "${AIPLAT_MGMT_MENU_STRICT:-1}" != "0" ]; then
    _MM_CMD=(python3 scripts/check_mgmt_menu_plane.py --strict)
else
    _MM_CMD=(python3 scripts/check_mgmt_menu_plane.py)
fi
if "${_MM_CMD[@]}" >/tmp/aiplat_mgmt_menu.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_mgmt_menu.txt 2>/dev/null; then
        echo "⚠️ (extras; set AIPLAT_MGMT_MENU_STRICT=0 to warn-only)"
        head -20 /tmp/aiplat_mgmt_menu.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_mgmt_menu.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99n: Factory HITL L1 reason 金标（NORM-HITL-001；默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_HITL_L1_STRICT=0 降 WARNING。
echo -n "§99n: hitl L1 reason codes: "
if [ "${AIPLAT_HITL_L1_STRICT:-1}" != "0" ]; then
    _HL_CMD=(python3 scripts/check_hitl_l1_reason_codes.py --strict)
else
    _HL_CMD=(python3 scripts/check_hitl_l1_reason_codes.py)
fi
if "${_HL_CMD[@]}" >/tmp/aiplat_hitl_l1.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_hitl_l1.txt 2>/dev/null; then
        echo "⚠️ (drift; set AIPLAT_HITL_L1_STRICT=0 to warn-only)"
        head -20 /tmp/aiplat_hitl_l1.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_hitl_l1.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99o: break-glass 豁免过期/schema（修正 #5；有文件则硬拦过期）──
# 正确路径：.aiplat/break_glass/*.yaml 按 scripts/baselines/break_glass.schema.md 填 reason/owner/expires_on/gates；过期须 follow_up_pr。
echo -n "§99o: break_glass: "
if python3 scripts/check_break_glass.py >/tmp/aiplat_break_glass.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_break_glass.txt 2>/dev/null; then
        echo "⚠️"
        head -20 /tmp/aiplat_break_glass.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -30 /tmp/aiplat_break_glass.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99p: C4 security-review bot fallback（默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_SECURITY_REVIEW_STRICT=0 降 WARNING。
# AIPLAT_SECURITY_BOT_UNAVAILABLE=1 且缺 security-review label → 触发。
# 正确路径：打 PR label security-review 并记人工审查；勿注释守卫冒充豁免。
echo -n "§99p: security-review fallback: "
if [ "${AIPLAT_SECURITY_REVIEW_STRICT:-1}" != "0" ]; then
    _SR_CMD=(python3 scripts/check_security_review_fallback.py --strict)
else
    _SR_CMD=(python3 scripts/check_security_review_fallback.py)
fi
if "${_SR_CMD[@]}" >/tmp/aiplat_sec_review_fb.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_sec_review_fb.txt 2>/dev/null; then
        echo "⚠️ (bot down without label; set AIPLAT_SECURITY_REVIEW_STRICT=0 to warn-only)"
        head -10 /tmp/aiplat_sec_review_fb.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -20 /tmp/aiplat_sec_review_fb.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99q: 契约语义探针 D1（G2；默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_CONTRACT_PROBES_STRICT=0 降 WARNING。正确路径：修 run/session/auth/facade，勿只写 changelog。
echo -n "§99q: contract probes: "
if [ "${AIPLAT_CONTRACT_PROBES_STRICT:-1}" != "0" ]; then
    _CP_CMD=(python3 scripts/contract_probes/run_all.py --strict)
else
    _CP_CMD=(python3 scripts/contract_probes/run_all.py)
fi
if "${_CP_CMD[@]}" >/tmp/aiplat_contract_probes.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_contract_probes.txt 2>/dev/null; then
        echo "⚠️ (set AIPLAT_CONTRACT_PROBES_STRICT=0 to warn-only)"
        head -30 /tmp/aiplat_contract_probes.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -40 /tmp/aiplat_contract_probes.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99r: SYS_ARCH changelog probes + 长度（D2；默认 STRICT）──
# Phase E：默认 STRICT；AIPLAT_SYS_ARCH_PROBES_STRICT=0 降 WARNING；超长用 --apply-archive。
echo -n "§99r: sys_arch changelog probes: "
if [ "${AIPLAT_SYS_ARCH_PROBES_STRICT:-1}" != "0" ]; then
    _SAP_CMD=(python3 scripts/check_sys_arch_changelog_probes.py --strict)
else
    _SAP_CMD=(python3 scripts/check_sys_arch_changelog_probes.py)
fi
if "${_SAP_CMD[@]}" >/tmp/aiplat_sys_arch_probes.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_sys_arch_probes.txt 2>/dev/null; then
        echo "⚠️ (set AIPLAT_SYS_ARCH_PROBES_STRICT=0 to warn-only)"
        head -30 /tmp/aiplat_sys_arch_probes.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -40 /tmp/aiplat_sys_arch_probes.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99s: quality-guarantee replay 集（Phase G；默认 STRICT）──
# AIPLAT_QG_REPLAY_STRICT=0 降 WARNING；正确路径：填满 replay_prs + 夹具绿。
echo -n "§99s: quality_guarantee replay: "
if [ "${AIPLAT_QG_REPLAY_STRICT:-1}" != "0" ]; then
    _QGR_CMD=(python3 scripts/check_quality_guarantee_replay.py --strict)
else
    _QGR_CMD=(python3 scripts/check_quality_guarantee_replay.py)
fi
if "${_QGR_CMD[@]}" >/tmp/aiplat_qg_replay.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_qg_replay.txt 2>/dev/null; then
        echo "⚠️ (set AIPLAT_QG_REPLAY_STRICT=0 to warn-only)"
        head -30 /tmp/aiplat_qg_replay.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -40 /tmp/aiplat_qg_replay.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99t: ci_gate_duration 预算（Phase H；默认 WARNING）──
# 墙钟自本脚本启动；预算 AIPLAT_CI_GATE_BUDGET_SECONDS（默认 1200）；
# AIPLAT_CI_GATE_DURATION_STRICT=1 硬拦。超预算先优化再升 ERROR。
export AIPLAT_CI_GATE_DURATION_SECONDS=$(( $(date +%s) - QG_CI_GATE_START ))
echo -n "§99t: ci_gate duration budget: "
if [ "${AIPLAT_CI_GATE_DURATION_STRICT:-0}" = "1" ]; then
    _CID_CMD=(python3 scripts/report_quality_guarantee_posture.py --check-budget --strict)
else
    _CID_CMD=(python3 scripts/report_quality_guarantee_posture.py --check-budget)
fi
if "${_CID_CMD[@]}" >/tmp/aiplat_ci_gate_dur.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_ci_gate_dur.txt 2>/dev/null; then
        echo "⚠️ (set AIPLAT_CI_GATE_DURATION_STRICT=1 to hard-fail)"
        head -10 /tmp/aiplat_ci_gate_dur.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -20 /tmp/aiplat_ci_gate_dur.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99u: 同一能力入口唯一 ratchet（NORM-API-001；默认 STRICT）──
# 同名 def + 参数重叠≥3 的平行入口净增；AIPLAT_CAP_ENTRY_STRICT=0 降 WARNING。
echo -n "§99u: capability-entry uniqueness: "
if [ "${AIPLAT_CAP_ENTRY_STRICT:-1}" = "0" ]; then
    _CE_CMD=(python3 scripts/check_capability_entry_uniqueness.py --warn-only)
else
    _CE_CMD=(python3 scripts/check_capability_entry_uniqueness.py --strict)
fi
if "${_CE_CMD[@]}" >/tmp/aiplat_cap_entry.txt 2>&1; then
    if grep -q '^WARNING:' /tmp/aiplat_cap_entry.txt 2>/dev/null; then
        echo "⚠️ (set AIPLAT_CAP_ENTRY_STRICT=1 to hard-fail)"
        head -10 /tmp/aiplat_cap_entry.txt 2>/dev/null | sed 's/^/   /'
    else
        echo "✅"
    fi
else
    echo "❌"
    FAIL=1
    head -20 /tmp/aiplat_cap_entry.txt 2>/dev/null | sed 's/^/   /'
fi

# ── §99v: A2 D4 API 路由离线契约快照（不进图谱；默认 STRICT）──
# 活抽取 vs docs/contracts/snapshots/api-routes.snapshot.json；AIPLAT_API_ROUTES_SNAPSHOT_STRICT=0 降 WARNING。
echo -n "§99v: api routes snapshot: "
if [ "${AIPLAT_API_ROUTES_SNAPSHOT_STRICT:-1}" = "0" ]; then
    if python3 scripts/api_routes_snapshot.py --check >/tmp/aiplat_api_routes_snap.txt 2>&1; then
        echo "✅"
    else
        echo "⚠️ (set AIPLAT_API_ROUTES_SNAPSHOT_STRICT=1 to hard-fail; --write to refresh)"
        head -15 /tmp/aiplat_api_routes_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
else
    if python3 scripts/api_routes_snapshot.py --check >/tmp/aiplat_api_routes_snap.txt 2>&1; then
        echo "✅"
    else
        echo "❌"
        FAIL=1
        head -20 /tmp/aiplat_api_routes_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
fi

# ── §99x: A2 D4 OpenAPI 路由骨架离线快照（不进图谱；默认 STRICT）──
# 活投影 vs docs/contracts/snapshots/openapi-routes.snapshot.json；AIPLAT_OPENAPI_ROUTES_SNAPSHOT_STRICT=0 降 WARNING。
echo -n "§99x: openapi routes snapshot: "
if [ "${AIPLAT_OPENAPI_ROUTES_SNAPSHOT_STRICT:-1}" = "0" ]; then
    if python3 scripts/openapi_routes_snapshot.py --check >/tmp/aiplat_openapi_routes_snap.txt 2>&1; then
        echo "✅"
    else
        echo "⚠️ (set AIPLAT_OPENAPI_ROUTES_SNAPSHOT_STRICT=1 to hard-fail; --write to refresh)"
        head -15 /tmp/aiplat_openapi_routes_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
else
    if python3 scripts/openapi_routes_snapshot.py --check >/tmp/aiplat_openapi_routes_snap.txt 2>&1; then
        echo "✅"
    else
        echo "❌"
        FAIL=1
        head -20 /tmp/aiplat_openapi_routes_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
fi

# ── §99y: A2 D4 deploy-units 离线快照（不进图谱；默认 STRICT）──
# 活投影 vs docs/contracts/snapshots/deploy-units.snapshot.json；AIPLAT_DEPLOY_UNITS_SNAPSHOT_STRICT=0 降 WARNING。
echo -n "§99y: deploy-units snapshot: "
if [ "${AIPLAT_DEPLOY_UNITS_SNAPSHOT_STRICT:-1}" = "0" ]; then
    if python3 scripts/deploy_units_snapshot.py --check >/tmp/aiplat_deploy_units_snap.txt 2>&1; then
        echo "✅"
    else
        echo "⚠️ (set AIPLAT_DEPLOY_UNITS_SNAPSHOT_STRICT=1 to hard-fail; --write to refresh)"
        head -15 /tmp/aiplat_deploy_units_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
else
    if python3 scripts/deploy_units_snapshot.py --check >/tmp/aiplat_deploy_units_snap.txt 2>&1; then
        echo "✅"
    else
        echo "❌"
        FAIL=1
        head -20 /tmp/aiplat_deploy_units_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
fi

# ── §99z: A2 D4 eval-cases 离线快照（不进图谱；默认 STRICT）──
# 活投影 vs docs/contracts/snapshots/eval-cases.snapshot.json；AIPLAT_EVAL_CASES_SNAPSHOT_STRICT=0 降 WARNING。
echo -n "§99z: eval-cases snapshot: "
if [ "${AIPLAT_EVAL_CASES_SNAPSHOT_STRICT:-1}" = "0" ]; then
    if python3 scripts/eval_cases_snapshot.py --check >/tmp/aiplat_eval_cases_snap.txt 2>&1; then
        echo "✅"
    else
        echo "⚠️ (set AIPLAT_EVAL_CASES_SNAPSHOT_STRICT=1 to hard-fail; --write to refresh)"
        head -15 /tmp/aiplat_eval_cases_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
else
    if python3 scripts/eval_cases_snapshot.py --check >/tmp/aiplat_eval_cases_snap.txt 2>&1; then
        echo "✅"
    else
        echo "❌"
        FAIL=1
        head -20 /tmp/aiplat_eval_cases_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
fi

# ── §99aa: A2 D4 span-surfaces 离线快照（不进图谱；默认 STRICT）──
# 活投影 vs docs/contracts/snapshots/span-surfaces.snapshot.json；AIPLAT_SPAN_SURFACES_SNAPSHOT_STRICT=0 降 WARNING。
echo -n "§99aa: span-surfaces snapshot: "
if [ "${AIPLAT_SPAN_SURFACES_SNAPSHOT_STRICT:-1}" = "0" ]; then
    if python3 scripts/span_surfaces_snapshot.py --check >/tmp/aiplat_span_surfaces_snap.txt 2>&1; then
        echo "✅"
    else
        echo "⚠️ (set AIPLAT_SPAN_SURFACES_SNAPSHOT_STRICT=1 to hard-fail; --write to refresh)"
        head -15 /tmp/aiplat_span_surfaces_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
else
    if python3 scripts/span_surfaces_snapshot.py --check >/tmp/aiplat_span_surfaces_snap.txt 2>&1; then
        echo "✅"
    else
        echo "❌"
        FAIL=1
        head -20 /tmp/aiplat_span_surfaces_snap.txt 2>/dev/null | sed 's/^/   /'
    fi
fi

# ── §99w: A2 D3/CAP-5 能力主数据 YAML（不进图谱；默认 STRICT）──
# 活抽取 vs docs/capabilities/capabilities.yaml；AIPLAT_CAPABILITIES_MASTER_STRICT=0 降 WARNING。
echo -n "§99w: capabilities master: "
if [ "${AIPLAT_CAPABILITIES_MASTER_STRICT:-1}" = "0" ]; then
    if python3 scripts/capabilities_master.py --check >/tmp/aiplat_cap_master.txt 2>&1; then
        echo "✅"
    else
        echo "⚠️ (set AIPLAT_CAPABILITIES_MASTER_STRICT=1 to hard-fail; --write to refresh)"
        head -15 /tmp/aiplat_cap_master.txt 2>/dev/null | sed 's/^/   /'
    fi
else
    if python3 scripts/capabilities_master.py --check >/tmp/aiplat_cap_master.txt 2>&1; then
        echo "✅"
    else
        echo "❌"
        FAIL=1
        head -20 /tmp/aiplat_cap_master.txt 2>/dev/null | sed 's/^/   /'
    fi
fi

# ── §73: Capability consumer verification (replaces deprecated caller_verify.sh) ──
# Phase 2.5 method-level wiring runs in phase_check.sh (method_verify.sh + wiring tests).
echo -n "§73: capability consumers wired: "
if bash scripts/verify_capability_consumers.sh >/dev/null 2>&1; then
    echo "✅"
else
    echo "❌ verify_capability_consumers.sh found issues"
    echo "   Run: bash scripts/verify_capability_consumers.sh for details"
    FAIL=1
fi

# ── Aggregate ──
echo ""; sep

# ── §0.4c: 守卫路由决策记录（HarnessEval routing_trace 借鉴——启用/跳过原因可审计） ──
# 由 AIPLAT_GUARD_TRACE_OUT 环境变量启用；默认关闭，不影响门禁。
# 产物：{run_id, mode, route_trace[{check, enabled, reason_selected, reason_skipped, result}], failed_guards, verdict}
if [ -n "${AIPLAT_GUARD_TRACE_OUT:-}" ]; then
    mkdir -p "$(dirname "$AIPLAT_GUARD_TRACE_OUT")" 2>/dev/null || true
    python3 - "$AIPLAT_GUARD_TRACE_OUT" "$QUICK_MODE" "$FAIL" "$FAIL_AST" "$FAIL_FE" "$FAIL_ARCH" "$FAIL_CAP" "$FAIL_EV" "$FAIL_UNDEF" "$FAIL_RULE" "${CI:-}" <<'PYEOF' >/dev/null 2>&1 || true
import json, os, sys, time
out, mode, fail = sys.argv[1], sys.argv[2], sys.argv[3]
vals = {"FAIL_AST": sys.argv[4], "FAIL_FE": sys.argv[5], "FAIL_ARCH": sys.argv[6],
        "FAIL_CAP": sys.argv[7], "FAIL_EV": sys.argv[8], "FAIL_UNDEF": sys.argv[9],
        "FAIL_RULE": sys.argv[10]}
is_ci = sys.argv[11] == "true"
quick = mode == "true"
trace = {
    "run_id": "arch-guard-" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()),
    "harness": "architecture_guard.sh",
    "mode": "quick" if quick else "full",
    "route_trace": [
        {"check": "phase1_guard_scripts", "enabled": True,
         "reason_selected": "核心守卫脚本（AST/frontend/arch/evidence/undefined/rule golden）",
         "reason_skipped": None,
         "result": "pass" if fail == "0" else "fail"},
        {"check": "phase2_secondary", "enabled": quick,
         "reason_selected": "quick 模式跑 lightweight frontmatter+doc-sync 后台检查",
         "reason_skipped": "full 模式由独立 CI job 执行",
         "result": "run" if quick else "skipped"},
        {"check": "capability_convergence", "enabled": (not quick),
         "reason_selected": "非 quick 且未设 SKIP_CAP_CONV 时执行能力收敛检查",
         "reason_skipped": "quick 模式或 SKIP_CAP_CONV 设置",
         "result": "skipped" if quick else ("pass" if vals["FAIL_CAP"] == "0" else "fail")},
        {"check": "phase3_engine_agnostic", "enabled": True,
         "reason_selected": "引擎层去业务化检查（§77-79）", "reason_skipped": None,
         "result": "run"},
        {"check": "phase4_genericity", "enabled": True,
         "reason_selected": "core/infra 通用性检查（§80-88）", "reason_skipped": None,
         "result": "run"},
        {"check": "phase5.5_compliance", "enabled": True,
         "reason_selected": "流程合规检查（§89-96 + §73 能力消费者）", "reason_skipped": None,
         "result": "run"},
        {"check": "§90_engine_hook_install", "enabled": (not is_ci),
         "reason_selected": "本地开发环境检查 pre-commit hook 安装",
         "reason_skipped": "CI/GitHub Actions 环境不需要本地 hook",
         "result": "skipped" if is_ci else "run"},
    ],
    "failed_guards": [k for k, v in vals.items() if v == "1"],
    "verdict": "pass" if fail == "0" else "fail",
}
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
with open(out, "w", encoding="utf-8") as f:
    json.dump(trace, f, ensure_ascii=False, indent=2)
PYEOF
    echo "  → guard route trace: $AIPLAT_GUARD_TRACE_OUT"
fi

if [ "$FAIL" -ne 0 ]; then
    echo "  ARCHITECTURE GUARD: one or more checks FAILED (all checks ran — see above)"
    # ── L2 经验回写（HarnessEval × SBA §5.5）：守卫失败自动登记为待验证经验 ──
    # 记录失败是安全的（gotchas=可逆日志）；验证/升级由后续运行或人工触发。
    _EF="aiPlat-platform/governance/experience_feedback/experience_feedback.py"
    python3 "$_EF" --register --rule "architecture-guard-fail" \
        --content "架构守卫执行失败（详见本次守卫日志）" --source architecture_guard \
        --confidence 0.9 --risk low >/dev/null 2>&1 || true
    sep; exit 1
else
    echo "  ARCHITECTURE GUARD: all checks passed"
    sep; exit 0
fi
