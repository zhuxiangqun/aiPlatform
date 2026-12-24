#!/usr/bin/env python3
"""check_capability_asset_lifecycle_gates.py — P5 能力资产统一生命周期静态守卫。

断言（防回归，非宣称全量退役 sanitize）：
  1. 工厂 deploy 硬消费 admit 两档门；不得静默写入工作区 agents/skills
  2. 可绑投影不以 capability_registry.yaml 为真源；媒体 remap 走 HANDLERS
  3. 执行期 Skill not found 不得触发资产生成（emit_bom / admit 写盘）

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
SANITIZE_PY = CORE / "harness" / "execution" / "factory_artifact_sanitize.py"
LOOP_DIR = CORE / "harness" / "execution" / "loop"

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


def run() -> list[str]:
    """执行全部 P5 守卫检查。

    Returns:
        违规字符串列表；空列表表示通过。
    """
    out: list[str] = []
    out.extend(_check_deploy_no_silent_workspace())
    out.extend(_check_no_second_existence_source())
    out.extend(_check_exec_not_found_not_codegen())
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
            "(deploy no silent workspace / no 2nd existence / exec≠codegen)"
        )
        return 0
    print("FAIL: capability-asset lifecycle gate regressions:")
    for v in violations:
        print(f"  - {v}")
    return 1 if args.ci else 1


if __name__ == "__main__":
    sys.exit(main())
