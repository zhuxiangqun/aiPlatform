"""A2 D4：API 路由离线契约快照防脱节。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "api_routes_snapshot.py"


@pytest.fixture(scope="module")
def snap_mod():
    """加载 scripts/api_routes_snapshot.py。"""
    spec = importlib.util.spec_from_file_location("api_routes_snapshot", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_api_routes_snapshot_file_exists(snap_mod):
    """仓库内须提交 api-routes.snapshot.json。"""
    assert snap_mod.DEFAULT_SNAPSHOT.is_file(), f"missing {snap_mod.DEFAULT_SNAPSHOT}"


def test_api_routes_snapshot_matches_live_extract(snap_mod):
    """
    活抽取须与已提交快照一致。

    若失败：python3 scripts/api_routes_snapshot.py --write
    """
    result = snap_mod.check_api_routes_snapshot()
    assert result["ok"], (
        f"drift expected={result['expected']} actual={result['actual']} "
        f"added={result['added'][:3]} removed={result['removed'][:3]}"
    )


def test_build_api_routes_snapshot_shape(snap_mod):
    """快照结构含 schema/routes，且声明不进图。"""
    snap = snap_mod.build_api_routes_snapshot()
    assert snap["schema_version"] == 1
    assert snap["route_count"] == len(snap["routes"])
    assert snap["route_count"] > 0
    assert "NOT embedded in graph" in str(snap.get("note") or "")
    first = snap["routes"][0]
    for key in ("method", "path", "raw", "file", "line"):
        assert key in first
    assert Path(first["file"]).parts
