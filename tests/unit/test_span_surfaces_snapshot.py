"""A2 D4：span-surfaces 离线快照防脱节。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "span_surfaces_snapshot.py"


@pytest.fixture(scope="module")
def snap_mod():
    """加载 scripts/span_surfaces_snapshot.py。"""
    spec = importlib.util.spec_from_file_location("span_surfaces_snapshot", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_span_surfaces_snapshot_file_exists(snap_mod):
    """仓库内须提交 span-surfaces.snapshot.json。"""
    assert snap_mod.DEFAULT_SNAPSHOT.is_file(), f"missing {snap_mod.DEFAULT_SNAPSHOT}"


def test_span_surfaces_snapshot_matches_live(snap_mod):
    """
    活投影须与已提交快照一致。

    若失败：python3 scripts/span_surfaces_snapshot.py --write
    """
    result = snap_mod.check_span_surfaces_snapshot()
    assert result["ok"], (
        f"drift expected={result['expected']} actual={result['actual']} "
        f"detail={result['detail']}"
    )


def test_build_span_surfaces_snapshot_shape(snap_mod):
    """骨架含 path_rules / surfaces，且声明不进图。"""
    snap = snap_mod.build_span_surfaces_snapshot()
    assert snap["schema_version"] == 1
    assert snap["path_rule_count"] == len(snap["path_rules"]) > 0
    assert snap["surface_count"] == len(snap["surfaces"]) > 0
    assert "NOT embedded in graph" in str(snap.get("note") or "")
    assert snap_mod.match_span_surface_for_path(
        "aiPlat-core/core/harness/syscalls/llm.py"
    ) == "syscall"
    assert (
        snap_mod.match_span_surface_for_path(
            "aiPlat-core/core/harness/observation/otel_bridge.py"
        )
        == "otel_bridge"
    )
