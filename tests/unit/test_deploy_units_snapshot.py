"""A2 D4：deploy-units 离线快照防脱节。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "deploy_units_snapshot.py"


@pytest.fixture(scope="module")
def snap_mod():
    """加载 scripts/deploy_units_snapshot.py。"""
    spec = importlib.util.spec_from_file_location("deploy_units_snapshot", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_deploy_units_snapshot_file_exists(snap_mod):
    """仓库内须提交 deploy-units.snapshot.json。"""
    assert snap_mod.DEFAULT_SNAPSHOT.is_file(), f"missing {snap_mod.DEFAULT_SNAPSHOT}"


def test_deploy_units_snapshot_matches_live(snap_mod):
    """
    活快照须与已提交快照一致。

    若失败：python3 scripts/deploy_units_snapshot.py --write
    """
    result = snap_mod.check_deploy_units_snapshot()
    assert result["ok"], (
        f"drift expected={result['expected']} actual={result['actual']} "
        f"detail={result['detail']}"
    )


def test_build_deploy_units_snapshot_shape(snap_mod):
    """快照含 services/path_rules，且声明不进图。"""
    snap = snap_mod.build_deploy_units_snapshot()
    assert snap["schema_version"] == 1
    assert snap["service_count"] == len(snap["services"])
    assert snap["service_count"] > 0
    assert snap["path_rule_count"] == len(snap["path_rules"])
    assert snap["path_rule_count"] > 0
    assert "NOT embedded in graph" in str(snap.get("note") or "")
    names = {s["name"] for s in snap["services"]}
    assert "core" in names and "platform" in names
    assert snap_mod.match_deploy_unit_for_path("aiPlat-core/core/server.py") == "core"
    assert (
        snap_mod.match_deploy_unit_for_path("aiPlat-management/frontend/src/App.tsx")
        == "frontend"
    )
