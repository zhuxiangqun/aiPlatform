"""CG-8：code_graph 离线路由快照索引（避免经 core 包导入触发重依赖）。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MOD_PATH = ROOT / "aiPlat-core" / "core" / "harness" / "knowledge" / "code_graph.py"


@pytest.fixture(scope="module")
def cg():
    """加载 code_graph.py 模块对象。"""
    import sys

    spec = importlib.util.spec_from_file_location("code_graph_cg8", MOD_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    # 为什么：dataclass 在装饰时读 sys.modules[cls.__module__]；未登记会 AttributeError
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_normalize_route_key(cg):
    assert cg._normalize_route_key("/api/core/wiki/pages") == "/wiki/pages"
    assert cg._normalize_route_key("/wiki/pages") == "/wiki/pages"


def test_snapshot_index_nonempty(cg):
    idx = cg.load_api_route_index_from_snapshot(ROOT)
    assert cg.code_graph_route_snapshot_enabled() is True
    assert len(idx) > 100


def test_kill_switch(cg, monkeypatch):
    monkeypatch.setenv("AIPLAT_CODE_GRAPH_ROUTE_SNAPSHOT", "0")
    assert cg.code_graph_route_snapshot_enabled() is False
    assert cg.load_api_route_index_from_snapshot(ROOT) == {}
