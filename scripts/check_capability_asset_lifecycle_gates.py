#!/usr/bin/env python3
"""check_capability_asset_lifecycle_gates.py — P5 能力资产统一生命周期静态守卫。

断言（防回归，非宣称全量退役 sanitize）：
  1. 工厂 deploy 硬消费 admit 两档门；不得静默写入工作区 agents/skills
  2. 可绑投影不以 capability_registry.yaml 为真源；媒体 remap 走 HANDLERS
  3. 执行期 Skill not found 不得触发资产生成（emit_bom / admit 写盘）
  4. Harness 禁止 Path0 Skill 实名字面量；策略走 factory_skill_policy + roles
  5. 媒体测真词表（role_signals / ac_ref / 口语针）须在 media_pack_true_test，禁回落到平台 enrich

Usage:
  python3 scripts/check_capability_asset_lifecycle_gates.py
  python3 scripts/check_capability_asset_lifecycle_gates.py --ci
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[1]
CORE = WORKSPACE / "aiPlat-core" / "core"
PLATFORM = WORKSPACE / "aiPlat-platform"

DEPLOY_PY = PLATFORM / "builder" / "builder_project_service.py"
ADMIT_PY = CORE / "harness" / "maintenance" / "asset_admit.py"
BOUNDARY_PY = CORE / "harness" / "maintenance" / "asset_boundary.py"
BOUNDARY_YAML = CORE / "harness" / "maintenance" / "asset_boundary_rules.yaml"
MEDIA_HANDLERS_PY = CORE / "apps" / "multimodal" / "media_skill_handlers.py"
SANITIZE_PY = CORE / "harness" / "execution" / "factory_artifact_sanitize.py"
HARNESS_DIR = CORE / "harness"
LOOP_DIR = CORE / "harness" / "execution" / "loop"

# 禁止在 Harness 重新引入的「实名 SSOT」符号（须走 YAML / Path0 roles）
_FORBIDDEN_HARNESS_SSOT_SYMBOLS = (
    "_INVENT_LIFECYCLE_SKILL_DROP",
    "_REPORT_AGGREGATOR_SKILL_NAMES",
    "_ARCH_QA_SKILL_ALIASES",
    "_FIELD_OWNER_SKILLS",
    "_DEFAULT_REPORT_SKILL",
    "_SKILL_AS_AGENT_IDENTITY",
)

# 执行期旁路：这些文件可出现 "Skill not found"，但禁止导入/调用生成入口
_EXEC_LOOP_FILES = (
    "react_dispatch.py",
    "react_step.py",
    "plan_execute_loop.py",
    "base.py",
)

_GEN_TRIGGER_NEEDLES = (
    "emit_bom_capability_drafts",
    "admit_capability_asset",
    "admit_capability_batch",
    "promote_factory_assets_to_workspace",
)


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(WORKSPACE))
    except ValueError:
        return str(path)


def _extract_function_source(path: Path, func_name: str) -> str | None:
    """用 AST 抽出顶层函数源码文本（含装饰器外的 def 体）。"""
    text = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return f"__PARSE_ERROR__:{exc}"
    lines = text.splitlines(keepends=True)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            start = node.lineno - 1
            end = getattr(node, "end_lineno", None) or node.lineno
            return "".join(lines[start:end])
    return None


def _check_deploy_no_silent_workspace() -> list[str]:
    """工厂 deploy：须有 admit 门；函数体内不得 copy 到 ~/.aiplat/{agents,skills}。"""
    violations: list[str] = []
    if not DEPLOY_PY.is_file():
        return [f"MISSING {_rel(DEPLOY_PY)} (factory deploy)"]

    text = DEPLOY_PY.read_text(encoding="utf-8")
    for needle in (
        "admit_capability_batch",
        "evaluate_deploy_gate",
        "workspace_written",
        "no workspace copy",
    ):
        if needle not in text:
            violations.append(
                f"{_rel(DEPLOY_PY)}: missing {needle!r} for deploy admit / no-silent-write gate"
            )

    body = _extract_function_source(DEPLOY_PY, "_deploy_to_app_for_project")
    if body is None:
        violations.append(
            f"{_rel(DEPLOY_PY)}: missing def _deploy_to_app_for_project (deploy gate target)"
        )
        return violations
    if body.startswith("__PARSE_ERROR__:"):
        violations.append(f"{_rel(DEPLOY_PY)}: AST parse failed: {body}")
        return violations

    # 禁：在 deploy 函数内把 agents/skills 拷进工作区根（晋升只走 promote）
    silent_patterns = [
        (
            r"shutil\.copy(?:2|tree)?\s*\([^)]*(?:agents|skills)",
            "shutil.copy* targeting agents/skills inside deploy",
        ),
        (
            r"get_aiplat_home\s*\(\s*\)[^;\n]{0,80}(?:/|['\"])agents",
            "get_aiplat_home()/agents path construction inside deploy",
        ),
        (
            r"get_aiplat_home\s*\(\s*\)[^;\n]{0,80}(?:/|['\"])skills",
            "get_aiplat_home()/skills path construction inside deploy",
        ),
        (
            r"promote_factory_assets_to_workspace\s*\(",
            "deploy must not call promote (explicit UI/API only)",
        ),
    ]
    for pat, label in silent_patterns:
        if re.search(pat, body):
            violations.append(f"{_rel(DEPLOY_PY)}::_deploy_to_app_for_project: {label}")

    if 'workspace_written' not in body:
        violations.append(
            f"{_rel(DEPLOY_PY)}::_deploy_to_app_for_project: must surface workspace_written"
        )
    # conformance 与 admit 必须分 try：conformance 可降级，admit 不可被同 try swallow
    if "deploy conformance scan skipped" not in body:
        violations.append(
            f"{_rel(DEPLOY_PY)}::_deploy_to_app_for_project: "
            "conformance must be isolated (deploy conformance scan skipped) "
            "so admit hard gate cannot be swallowed with it"
        )
    if "admit_deploy_gate_error" not in body:
        violations.append(
            f"{_rel(DEPLOY_PY)}::_deploy_to_app_for_project: "
            "admit gate exceptions must return admit_deploy_gate_error (not soft-ok)"
        )
    # AST：admit_capability_batch 不得落在 except 含 swallowing non-critical 的 try 体内
    try:
        fn_tree = ast.parse(body)
    except SyntaxError:
        fn_tree = None
    if fn_tree is not None:
        for node in ast.walk(fn_tree):
            if not isinstance(node, ast.Try):
                continue
            try_src = ast.get_source_segment(body, node) or ""
            if "admit_capability_batch" not in try_src:
                continue
            handlers_src = "\n".join(
                (ast.get_source_segment(body, h) or "") for h in node.handlers
            )
            if "swallowing non-critical exception" in handlers_src:
                violations.append(
                    f"{_rel(DEPLOY_PY)}::_deploy_to_app_for_project: "
                    "admit_capability_batch must not sit in a try whose except "
                    "swallows non-critical (old_fallback / failure_as_success)"
                )
                break
    return violations


def _check_no_second_existence_source() -> list[str]:
    """可绑投影 / 媒体 remap：禁止第二套存在性真源。"""
    violations: list[str] = []

    if not ADMIT_PY.is_file():
        violations.append(f"MISSING {_rel(ADMIT_PY)} (list_bindable)")
    else:
        admit_text = ADMIT_PY.read_text(encoding="utf-8")
        if "def list_bindable_capabilities" not in admit_text:
            violations.append(f"{_rel(ADMIT_PY)}: missing list_bindable_capabilities")
        # 函数体内不得把 capability_registry.yaml 当 catalog 读取
        fn = _extract_function_source(ADMIT_PY, "list_bindable_capabilities")
        if fn and not fn.startswith("__PARSE_ERROR__:"):
            if "capability_registry.yaml" in fn and (
                "open(" in fn or "Path(" in fn or "read_text" in fn or "safe_load" in fn
            ):
                violations.append(
                    f"{_rel(ADMIT_PY)}::list_bindable_capabilities: "
                    "must not load capability_registry.yaml as bind catalog"
                )
            # 正向：媒体侧须走平台 HANDLERS 投影入口
            if "list_platform_media_skill_names" not in fn and "HANDLERS" not in fn:
                violations.append(
                    f"{_rel(ADMIT_PY)}::list_bindable_capabilities: "
                    "must project media via HANDLERS / list_platform_media_skill_names"
                )
        elif fn and fn.startswith("__PARSE_ERROR__:"):
            violations.append(f"{_rel(ADMIT_PY)}: AST parse failed: {fn}")

    if not SANITIZE_PY.is_file():
        violations.append(f"MISSING {_rel(SANITIZE_PY)} (media normalize)")
    else:
        san_text = SANITIZE_PY.read_text(encoding="utf-8")
        fn = _extract_function_source(SANITIZE_PY, "normalize_media_skill_names")
        if fn is None:
            violations.append(
                f"{_rel(SANITIZE_PY)}: missing normalize_media_skill_names"
            )
        elif fn.startswith("__PARSE_ERROR__:"):
            violations.append(f"{_rel(SANITIZE_PY)}: AST parse failed: {fn}")
        else:
            if "HANDLERS" not in fn and "resolve_media_handler_name" not in fn:
                violations.append(
                    f"{_rel(SANITIZE_PY)}::normalize_media_skill_names: "
                    "must use HANDLERS / resolve_media_handler_name (no private canonical set)"
                )
            # 私有 frozenset 当「可绑真源」是第二套存在性判定（允许 REPORT 等局部 token）
            if re.search(
                r"MEDIA_(?:SKILL_)?(?:NAMES|CANONICAL|CATALOG)\s*=\s*frozenset",
                san_text,
            ):
                violations.append(
                    f"{_rel(SANITIZE_PY)}: private MEDIA_* frozenset catalog forbidden "
                    "(HANDLERS is SSOT)"
                )
            # P1-retire：折叠 exclusive 须委托 HANDLERS，禁硬编码五媒体名表
            if "_platform_media_canonical_names" not in san_text:
                violations.append(
                    f"{_rel(SANITIZE_PY)}: missing _platform_media_canonical_names "
                    "(P1-retire: fold exclusive must use HANDLERS projection)"
                )
            if re.search(
                r'exclusive\s*=\s*\{\s*["\']speech_analyzer["\']',
                san_text,
            ):
                violations.append(
                    f"{_rel(SANITIZE_PY)}: hardcoded exclusive media set forbidden "
                    "(use _platform_media_canonical_names)"
                )
            if re.search(r"^_PLATFORM_TOOL_NAMES\s*=\s*frozenset", san_text, re.M):
                violations.append(
                    f"{_rel(SANITIZE_PY)}: _PLATFORM_TOOL_NAMES frozenset as SSOT forbidden "
                    "(use _platform_tool_names → list_bindable; FALLBACK only OK)"
                )
    return violations


def _check_exec_not_found_not_codegen() -> list[str]:
    """执行期 not found ≠ 生成触发器。"""
    violations: list[str] = []
    if not LOOP_DIR.is_dir():
        return [f"MISSING {_rel(LOOP_DIR)} (execution loop)"]

    for name in _EXEC_LOOP_FILES:
        path = LOOP_DIR / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        hits = [n for n in _GEN_TRIGGER_NEEDLES if n in text]
        if hits:
            violations.append(
                f"{_rel(path)}: execution loop must not call asset generation "
                f"on miss; found {hits!r} (not found → defect/alert only)"
            )
    return violations


def _path0_canonical_names() -> set[str]:
    """从 media_skill_handlers ``_CANONICAL`` 解析规范名（不 import 重模块）。"""
    if not MEDIA_HANDLERS_PY.is_file():
        return set()
    text = MEDIA_HANDLERS_PY.read_text(encoding="utf-8")
    m = re.search(r"_CANONICAL\s*=\s*\{([^}]+)\}", text, re.S)
    if not m:
        return set()
    return set(re.findall(r"""["']([a-z][a-z0-9_]*)["']\s*:""", m.group(1)))


def _docstring_line_set(tree: ast.AST) -> set[int]:
    """模块/类/函数 docstring 覆盖的行号。"""
    lines: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            continue
        if not node.body:
            continue
        first = node.body[0]
        if not isinstance(first, ast.Expr):
            continue
        val = first.value
        if not (isinstance(val, ast.Constant) and isinstance(val.value, str)):
            continue
        start = getattr(first, "lineno", None) or getattr(val, "lineno", None)
        end = getattr(first, "end_lineno", None) or getattr(val, "end_lineno", None) or start
        if start:
            lines.update(range(int(start), int(end or start) + 1))
    return lines


def _check_no_path0_skill_literals_in_harness() -> list[str]:
    """Harness 禁止 Path0 canonical Skill 实名字面量（须 role / catalog）。

    允许：docstring；禁止：代码字符串比较 / 元组分支 / 局部 SSOT frozenset。
    """
    violations: list[str] = []
    canon = _path0_canonical_names()
    if not canon:
        violations.append(
            f"{_rel(MEDIA_HANDLERS_PY)}: cannot parse _CANONICAL keys "
            "(Path0 catalog SSOT missing)"
        )
        return violations

    if not HARNESS_DIR.is_dir():
        return [f"MISSING {_rel(HARNESS_DIR)}"]

    for path in sorted(HARNESS_DIR.rglob("*.py")):
        if "test_" in path.name or path.name == "__init__.py":
            continue
        try:
            src = path.read_text(encoding="utf-8")
            tree = ast.parse(src)
        except (OSError, SyntaxError) as exc:
            violations.append(f"{_rel(path)}: parse failed: {exc}")
            continue
        docs = _docstring_line_set(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            val = node.value.strip()
            if val not in canon:
                continue
            lineno = int(getattr(node, "lineno", 0) or 0)
            if lineno in docs:
                continue
            violations.append(
                f"{_rel(path)}:{lineno}: Path0 skill literal {val!r} forbidden in harness; "
                "use default_platform_skill_for_role / platform_media_skills_for_role "
                "(SSOT: media_skill_handlers roles + asset_boundary_rules factory_skill_policy)"
            )

        # 禁止重新引入已退役的实名 SSOT 符号
        for sym in _FORBIDDEN_HARNESS_SSOT_SYMBOLS:
            if re.search(rf"^{re.escape(sym)}\s*=", src, re.M):
                violations.append(
                    f"{_rel(path)}: forbidden SSOT symbol {sym}= "
                    "(use asset_boundary_rules.yaml factory_skill_policy + Path0 roles)"
                )
    return violations


def _check_factory_skill_policy_wiring() -> list[str]:
    """YAML factory_skill_policy + Path0 roles + sanitize 消费接线必须存在。"""
    violations: list[str] = []
    if not BOUNDARY_YAML.is_file():
        violations.append(f"MISSING {_rel(BOUNDARY_YAML)}")
    else:
        ytxt = BOUNDARY_YAML.read_text(encoding="utf-8")
        if "factory_skill_policy:" not in ytxt:
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: missing factory_skill_policy "
                "(invent lifecycle / role remap SSOT)"
            )
        for key in (
            "invent_lifecycle_drop:",
            "remap_invent_lifecycle_to_role:",
        ):
            if key not in ytxt:
                violations.append(f"{_rel(BOUNDARY_YAML)}: factory_skill_policy missing {key}")
        # path0 内部 helper 名单归属 media_pack_true_test（pack 门控）
        if "path0_internal_tool_creates:" not in ytxt:
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: missing path0_internal_tool_creates "
                "(under media_pack_true_test)"
            )
        if "media_pack_true_test:" not in ytxt:
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: missing media_pack_true_test "
                "(role/ac_ref/fixture/path0 SSOT)"
            )

    if not MEDIA_HANDLERS_PY.is_file():
        violations.append(f"MISSING {_rel(MEDIA_HANDLERS_PY)}")
    else:
        mtxt = MEDIA_HANDLERS_PY.read_text(encoding="utf-8")
        for needle in ("_SKILL_ROLES", "_DEFAULT_BY_ROLE", "default_by_role"):
            if needle not in mtxt:
                violations.append(
                    f"{_rel(MEDIA_HANDLERS_PY)}: missing {needle} "
                    "(Path0 role catalog for harness)"
                )

    if not BOUNDARY_PY.is_file():
        violations.append(f"MISSING {_rel(BOUNDARY_PY)}")
    else:
        btxt = BOUNDARY_PY.read_text(encoding="utf-8")
        for fn in (
            "def get_factory_skill_policy",
            "def default_platform_skill_for_role",
            "def platform_media_skills_for_role",
            "def is_invent_lifecycle_skill_name",
        ):
            if fn not in btxt:
                violations.append(f"{_rel(BOUNDARY_PY)}: missing {fn}")

    if not SANITIZE_PY.is_file():
        violations.append(f"MISSING {_rel(SANITIZE_PY)}")
    else:
        stxt = SANITIZE_PY.read_text(encoding="utf-8")
        if "_default_skill_for_role" not in stxt and "default_platform_skill_for_role" not in stxt:
            violations.append(
                f"{_rel(SANITIZE_PY)}: must call _default_skill_for_role / "
                "default_platform_skill_for_role (no Path0 skill name branching)"
            )
        if (
            "_field_owner_roles" not in stxt
            and "get_media_pack_field_policy" not in stxt
        ):
            violations.append(
                f"{_rel(SANITIZE_PY)}: missing _field_owner_roles / "
                "get_media_pack_field_policy "
                "(field ownership must be YAML role-keyed, not skill-id-keyed)"
            )
        if "media_pack_contract_ok" not in stxt and "media_pack_contracts" not in stxt:
            violations.append(
                f"{_rel(SANITIZE_PY)}: must delegate contract checks to "
                "apps/multimodal/media_pack_contracts "
                "(no harness-owned *_contract_ok heuristics)"
            )
        if BOUNDARY_YAML.is_file():
            ytxt = BOUNDARY_YAML.read_text(encoding="utf-8")
            if "media_pack_field_policy:" not in ytxt or "field_owner_roles:" not in ytxt:
                violations.append(
                    f"{_rel(BOUNDARY_YAML)}: missing media_pack_field_policy.field_owner_roles"
                )
    return violations


_MEDIA_PATH0_ROLES = frozenset(
    {"vision", "speech", "subtitle", "ingress", "aggregator", "qa"}
)


def _check_media_pack_true_test_ssot() -> list[str]:
    """媒体测真词表不得回落到平台 true_test_* 段（防 pack 关仍吃媒体语义）。"""
    violations: list[str] = []
    if not BOUNDARY_YAML.is_file():
        return [f"missing {_rel(BOUNDARY_YAML)}"]
    try:
        import yaml
    except ImportError:
        return [f"{_rel(BOUNDARY_YAML)}: PyYAML required for media_pack_true_test SSOT check"]
    try:
        raw = yaml.safe_load(BOUNDARY_YAML.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        return [f"{_rel(BOUNDARY_YAML)}: YAML parse failed: {exc}"]
    if not isinstance(raw, dict):
        return [f"{_rel(BOUNDARY_YAML)}: root must be mapping"]

    ttrs = raw.get("true_test_role_signals")
    if isinstance(ttrs, dict):
        leaked = sorted(_MEDIA_PATH0_ROLES.intersection({str(k).strip().lower() for k in ttrs}))
        if leaked:
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: true_test_role_signals must not hold media Path0 "
                f"roles {leaked}; move to media_pack_true_test.role_signals"
            )

    teg = raw.get("true_test_enrich_gates")
    if isinstance(teg, dict):
        if isinstance(teg.get("ac_ref_by_role"), dict) and teg.get("ac_ref_by_role"):
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: true_test_enrich_gates.ac_ref_by_role forbidden; "
                "use media_pack_true_test.ac_ref_by_role"
            )
        if isinstance(teg.get("assert_text_rewrites"), dict) and teg.get("assert_text_rewrites"):
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: true_test_enrich_gates.assert_text_rewrites forbidden; "
                "use media_pack_true_test.assert_text_rewrites"
            )
        skip = teg.get("skip_tokens") if isinstance(teg.get("skip_tokens"), list) else []
        media_skip = {"no_audio", "no_subtitle"}
        hit = sorted(media_skip.intersection({str(x).strip().lower() for x in skip}))
        if hit:
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: true_test_enrich_gates.skip_tokens must not hold "
                f"{hit}; move to media_pack_true_test.skip_tokens"
            )
        fext = teg.get("file_ext_tokens") if isinstance(teg.get("file_ext_tokens"), list) else []
        media_ext = {"non_video"}
        hit_ex = sorted(media_ext.intersection({str(x).strip().lower() for x in fext}))
        if hit_ex:
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: true_test_enrich_gates.file_ext_tokens must not hold "
                f"{hit_ex}; move to media_pack_true_test.file_ext_tokens"
            )

    mtt = raw.get("media_pack_true_test")
    if not isinstance(mtt, dict):
        violations.append(f"{_rel(BOUNDARY_YAML)}: missing media_pack_true_test section")
    else:
        rs = mtt.get("role_signals")
        if not isinstance(rs, dict) or not rs:
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: media_pack_true_test.role_signals required"
            )
        acr = mtt.get("ac_ref_by_role")
        if not isinstance(acr, dict) or not acr:
            violations.append(
                f"{_rel(BOUNDARY_YAML)}: media_pack_true_test.ac_ref_by_role required"
            )
        # loader 必须透传 media_pack_true_test（否则 pack 词表永远合并不进）
        if BOUNDARY_PY.is_file():
            btxt = BOUNDARY_PY.read_text(encoding="utf-8")
            if 'raw.get("media_pack_true_test")' not in btxt and "media_pack_true_test" not in btxt:
                violations.append(
                    f"{_rel(BOUNDARY_PY)}: load_asset_boundary_rules must pass through "
                    "media_pack_true_test"
                )
    return violations


def _check_factory_bind_create_ssot() -> list[str]:
    """§C：工厂 Bind→Create API + 团队通用门名 + 补 BOM CLI 必须存在。"""
    violations: list[str] = []
    if not ADMIT_PY.is_file():
        violations.append(f"MISSING {_rel(ADMIT_PY)}")
    else:
        txt = ADMIT_PY.read_text(encoding="utf-8")
        if "def list_factory_bindable_assets" not in txt:
            violations.append(
                f"{_rel(ADMIT_PY)}: missing list_factory_bindable_assets "
                "(factory bind catalog; not Path0 privilege API)"
            )
        if "def backfill_capability_bom" not in txt:
            violations.append(
                f"{_rel(ADMIT_PY)}: missing backfill_capability_bom (disk-only repair)"
            )

    facade = WORKSPACE / "aiPlat-core" / "core" / "api" / "core_facade.py"
    if facade.is_file():
        ftxt = facade.read_text(encoding="utf-8")
        if "def list_factory_bindable_assets" not in ftxt:
            violations.append(
                f"{_rel(facade)}: missing list_factory_bindable_assets export"
            )
    else:
        violations.append(f"MISSING {_rel(facade)}")

    team_seed = (
        WORKSPACE
        / "aiPlat-core"
        / "core"
        / "workspace_seeds"
        / "teams"
        / "default.yaml"
    )
    if team_seed.is_file():
        ytxt = team_seed.read_text(encoding="utf-8")
        # 通用门名须出现；禁止只留媒体特权键而无通用别名
        if "ensure_asset_consistency:" not in ytxt:
            violations.append(
                f"{_rel(team_seed)}: missing ensure_asset_consistency "
                "(prefer over normalize_media_skill_names-only)"
            )
        if "ensure_skill_contracts:" not in ytxt:
            violations.append(
                f"{_rel(team_seed)}: missing ensure_skill_contracts "
                "(prefer over ensure_platform_media_skill_contracts-only)"
            )
    else:
        violations.append(f"MISSING {_rel(team_seed)}")

    cli = WORKSPACE / "scripts" / "factory_backfill_bom.py"
    if not cli.is_file():
        violations.append(f"MISSING {_rel(cli)} (legacy project BOM backfill)")
    return violations


def run() -> list[str]:
    """执行全部 P5 守卫检查。

    Returns:
        违规字符串列表；空列表表示通过。
    """
    out: list[str] = []
    out.extend(_check_deploy_no_silent_workspace())
    out.extend(_check_no_second_existence_source())
    out.extend(_check_exec_not_found_not_codegen())
    out.extend(_check_no_path0_skill_literals_in_harness())
    out.extend(_check_factory_skill_policy_wiring())
    out.extend(_check_media_pack_true_test_ssot())
    out.extend(_check_factory_bind_create_ssot())
    return out


def main(argv: list[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 可选参数列表。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ci", action="store_true", help="exit 1 on violations")
    args = ap.parse_args(argv)
    violations = run()
    if not violations:
        print(
            "OK: capability-asset lifecycle gates "
            "(deploy / existence / exec≠codegen / no Path0 literals / skill policy / "
            "media_pack true_test SSOT / bind-create SSOT)"
        )
        return 0
    print("FAIL: capability-asset lifecycle gate regressions:")
    for v in violations:
        print(f"  - {v}")
    return 1 if args.ci else 1


if __name__ == "__main__":
    sys.exit(main())
