"""P5: 能力资产统一生命周期守卫 — deploy 不静默写工作区；无第二套存在性；执行≠生成。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from core.harness.maintenance.asset_admit import list_bindable_capabilities


def _workspace_root() -> Path:
    # .../aiPlat-core/core/tests/unit/test_harness → workspace = parents[5]
    return Path(__file__).resolve().parents[5]


def test_check_capability_asset_lifecycle_gates_ci():
    root = _workspace_root()
    script = root / "scripts" / "check_capability_asset_lifecycle_gates.py"
    assert script.is_file(), f"missing {script}"
    proc = subprocess.run(
        [sys.executable, str(script), "--ci"],
        cwd=str(root),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_list_bindable_not_capability_registry_keys():
    """投影源是运行时注册表，不是 capability_registry 文档键名集合。"""
    cat = list_bindable_capabilities()
    assert isinstance(cat, dict)
    for key in ("media", "tools", "mcp_tools", "engine_skills"):
        assert key in cat
        assert isinstance(cat[key], list)
    # 文档登记里的守卫脚本名不应出现在可绑 media/tools 投影里
    flat = {str(x) for k in cat.values() for x in (k or [])}
    assert "check_capability_asset_lifecycle_gates" not in flat
    assert "admit_capability_asset" not in flat


def test_deploy_success_declares_workspace_not_written():
    """成功 deploy 回执须显式 workspace_written=False（P5 可观测）。"""
    root = _workspace_root()
    deploy_py = root / "aiPlat-platform" / "builder" / "builder_project_service.py"
    text = deploy_py.read_text(encoding="utf-8")
    # 成功 return 块附近须含 workspace_written
    assert '"workspace_written": False' in text or "'workspace_written': False" in text
    assert "admit_capability_batch" in text
    assert "evaluate_deploy_gate" in text


def test_deploy_admit_hard_gate_not_swallowed_with_conformance():
    """defect-gate: conformance 可 swallow；admit 硬门独立，异常→ok=False。"""
    import ast

    root = _workspace_root()
    deploy_py = root / "aiPlat-platform" / "builder" / "builder_project_service.py"
    text = deploy_py.read_text(encoding="utf-8")
    tree = ast.parse(text)
    body = None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
            node.name == "_deploy_to_app_for_project"
        ):
            body = "".join(text.splitlines(True)[node.lineno - 1 : node.end_lineno])
            break
    assert body, "missing _deploy_to_app_for_project"
    assert "deploy conformance scan skipped" in body
    assert body.find("admit_capability_batch") > body.find(
        "deploy conformance scan skipped"
    )
    assert "admit_deploy_gate_error" in body
    fn_tree = ast.parse(body)
    for node in ast.walk(fn_tree):
        if not isinstance(node, ast.Try):
            continue
        try_src = ast.get_source_segment(body, node) or ""
        if "admit_capability_batch" not in try_src:
            continue
        handlers_src = "\n".join(
            (ast.get_source_segment(body, h) or "") for h in node.handlers
        )
        assert "swallowing non-critical exception" not in handlers_src, (
            "admit in try whose except swallows → failure_as_success"
        )
