"""compat /workbench/fde-dashboard 经 CoreFacade.dispatch，禁止直导 apps.fde。"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest


def test_compat_source_has_no_apps_fde_import():
    """生产路由不得 ImportFrom apps.*。"""
    root = Path(__file__).resolve().parents[4]
    path = root / "core" / "api" / "routers" / "compat.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("apps."):
            pytest.fail(f"compat.py imports {node.module} at line {node.lineno}")


@pytest.mark.asyncio
async def test_compat_fde_dashboard_dispatches_registered_handler():
    """Handler 已注册时 compat 返回 collector 数据，不造假零队列。"""
    from core.api.core_facade import register_handler
    from core.api.routers.compat import compat_workbench_fde_dashboard

    async def _fake_dash():
        return {"pending_decisions": [{"id": "p1"}], "timeline": []}

    register_handler("fde_dashboard", _fake_dash)
    out = await compat_workbench_fde_dashboard()
    assert out["data"]["pending_decisions"][0]["id"] == "p1"
