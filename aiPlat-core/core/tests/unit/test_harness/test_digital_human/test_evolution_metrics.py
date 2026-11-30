"""evolution_metrics：真历史落盘 + 节流。"""
from __future__ import annotations

from core.apps.digital_human.service.evolution_metrics import (
    _clear_metrics_for_tests,
    append_goal_metrics,
    load_all_series,
    load_goal_series,
)


def test_append_throttle_and_load(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_metrics_for_tests()
    r1 = append_goal_metrics(
        [{"goal_id": "g1", "value": 0.1, "meets": False, "baseline_missing": False}],
        min_interval_sec=300,
        now=1000,
    )
    assert r1["ok"] is True
    assert r1["written"] == 1
    r2 = append_goal_metrics(
        [{"goal_id": "g1", "value": 0.2, "meets": False}],
        min_interval_sec=300,
        now=1100,
    )
    assert r2["written"] == 0
    assert r2["skipped"] == 1
    r3 = append_goal_metrics(
        [{"goal_id": "g1", "value": 0.3, "meets": True}],
        min_interval_sec=300,
        now=1000 + 301,
    )
    assert r3["written"] == 1
    series = load_goal_series("g1")
    assert len(series) == 2
    assert series[0]["value"] == 0.1
    assert series[1]["value"] == 0.3
    all_s = load_all_series()
    assert "g1" in all_s
    assert len(all_s["g1"]) == 2


def test_snapshot_includes_series(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_TRAJECTORY_DIR", str(tmp_path / "traj"))
    _clear_metrics_for_tests()
    from core.apps.digital_human.service.evolution_proposals import _clear_proposals_for_tests
    from core.apps.digital_human.service.evolution_status import get_evolution_status_snapshot
    from core.harness.knowledge.context_bus import _clear_context_bus_diagnostics_for_tests

    _clear_proposals_for_tests()
    _clear_context_bus_diagnostics_for_tests()
    snap = get_evolution_status_snapshot(limit=10)
    assert snap["ok"] is True
    assert "series" in snap
    assert isinstance(snap["series"], dict)
    goals = (snap.get("goals") or {}).get("goals") or []
    assert len(goals) == 7
    # 首次测完应写入各域至少一点
    assert len(snap["series"]) == 7
    for g in goals:
        gid = str(g.get("goal_id") or "")
        assert gid in snap["series"]
        assert len(snap["series"][gid]) >= 1
