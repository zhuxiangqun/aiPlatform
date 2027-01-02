"""A2 D4：OpenAPI 路由骨架离线快照防脱节。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "openapi_routes_snapshot.py"


@pytest.fixture(scope="module")
def snap_mod():
    """加载 scripts/openapi_routes_snapshot.py。"""
    spec = importlib.util.spec_from_file_location("openapi_routes_snapshot", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_openapi_routes_snapshot_file_exists(snap_mod):
    """仓库内须提交 openapi-routes.snapshot.json。"""
    assert snap_mod.DEFAULT_SNAPSHOT.is_file(), f"missing {snap_mod.DEFAULT_SNAPSHOT}"


def test_openapi_routes_snapshot_matches_live(snap_mod):
    """
    活骨架须与已提交快照一致。

    若失败：python3 scripts/openapi_routes_snapshot.py --write
    """
    result = snap_mod.check_openapi_routes_snapshot()
    assert result["ok"], (
        f"drift expected={result['expected']} actual={result['actual']} "
        f"added={result['added'][:3]} removed={result['removed'][:3]}"
    )


def test_build_openapi_routes_snapshot_shape(snap_mod):
    """骨架为 OpenAPI 3、含 paths，且声明不进图 / 非 app.openapi。"""
    snap = snap_mod.build_openapi_routes_snapshot()
    assert snap["openapi"] == "3.0.3"
    assert snap["schema_version"] == 1
    assert snap["path_count"] == len(snap["paths"])
    assert snap["operation_count"] > 0
    assert "NOT embedded in graph" in str(snap.get("note") or "")
    assert "NOT app.openapi" in str(snap["info"]["description"])
    # 任取一条 path 含至少一种标准方法或 x-aiplat-all
    first_path, first_item = next(iter(snap["paths"].items()))
    assert first_path.startswith("/")
    assert isinstance(first_item, dict) and first_item
