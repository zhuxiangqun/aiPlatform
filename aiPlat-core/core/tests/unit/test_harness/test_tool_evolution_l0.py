"""tool_evolution：L0 状态机 + 窗口/Wilson/正确性标注基建。"""

from __future__ import annotations

import asyncio

import pytest

from core.harness.optimization.tool_evolution import (
    AutoToolRegenerator,
    ToolEvolutionEngine,
    _reset_tool_evolution_singletons_for_tests,
    tool_evolution_dry_run,
    tool_evolution_enabled,
    tool_evolution_min_samples,
    wilson_lower_bound,
)


@pytest.fixture(autouse=True)
def _reset_singletons(monkeypatch):
    _reset_tool_evolution_singletons_for_tests()
    # 测试用较小样本门槛，避免每次 seed 30 次
    monkeypatch.setenv("AIPLAT_TOOL_EVOLUTION_MIN_SAMPLES", "10")
    monkeypatch.setenv("AIPLAT_TOOL_EVOLUTION_WINDOW_DAYS", "30")
    yield
    _reset_tool_evolution_singletons_for_tests()


def _seed_transport_failures(
    engine: ToolEvolutionEngine,
    name: str = "weak_tool",
    n: int = 10,
) -> None:
    for _ in range(n):
        engine.record_call(
            name,
            transport_success=False,
            error_type="boom",
            error_message="x",
        )


def test_env_defaults(monkeypatch):
    monkeypatch.delenv("AIPLAT_TOOL_EVOLUTION_ENABLED", raising=False)
    monkeypatch.delenv("AIPLAT_TOOL_EVOLUTION_DRY_RUN", raising=False)
    monkeypatch.delenv("AIPLAT_TOOL_EVOLUTION_MIN_SAMPLES", raising=False)
    assert tool_evolution_enabled() is False
    assert tool_evolution_dry_run() is True
    assert tool_evolution_min_samples() == 30


def test_wilson_lower_bound_monotonic():
    assert wilson_lower_bound(0, 0) == 0.0
    assert wilson_lower_bound(10, 10) > wilson_lower_bound(1, 10)
    # 小样本全成功时下界仍明显低于 1
    assert wilson_lower_bound(10, 10) < 1.0


def test_dry_run_does_not_write_status(tmp_path):
    db = str(tmp_path / "tool_metrics.db")
    engine = ToolEvolutionEngine(db_path=db)
    _seed_transport_failures(engine)
    regen = AutoToolRegenerator(engine)
    candidates = asyncio.run(regen.regenerate_underperforming(dry_run=True))
    assert len(candidates) == 1
    assert candidates[0]["action"] == "deprecate"
    assert candidates[0]["written"] is False
    assert candidates[0]["dry_run"] is True
    assert candidates[0]["metric_kind"] == "transport_success"
    assert "wilson_lb" in candidates[0]
    assert engine.get_tool_status("weak_tool") == "active"


def test_explicit_not_dry_run_writes_status(tmp_path):
    db = str(tmp_path / "tool_metrics.db")
    engine = ToolEvolutionEngine(db_path=db)
    _seed_transport_failures(engine)
    regen = AutoToolRegenerator(engine)
    candidates = asyncio.run(regen.regenerate_underperforming(dry_run=False))
    assert candidates[0]["written"] is True
    assert engine.get_tool_status("weak_tool") == "deprecated"


def test_get_tool_stats_historical_unconsumed(tmp_path):
    db = str(tmp_path / "tool_metrics.db")
    engine = ToolEvolutionEngine(db_path=db)
    engine.record_call("a", transport_success=True)
    engine.mark_deprecated("a")
    stats = engine.get_tool_stats()
    assert stats["deprecated_tools"] == 1
    assert stats["deprecated_tools_label"] == "historical_unconsumed"
    assert stats["consumed_by_runtime"] is False
    assert stats["call_events"] >= 1


def test_record_call_on_conflict_does_not_revive_status(tmp_path):
    db = str(tmp_path / "tool_metrics.db")
    engine = ToolEvolutionEngine(db_path=db)
    engine.record_call("a", transport_success=True)
    engine.mark_deprecated("a")
    engine.record_call("a", transport_success=True)
    assert engine.get_tool_status("a") == "deprecated"


def test_unknown_transport_does_not_inflate_success(tmp_path):
    db = str(tmp_path / "tool_metrics.db")
    engine = ToolEvolutionEngine(db_path=db)
    for _ in range(10):
        engine.record_call("u", transport_success=None)
    # 未知不进 underperforming（无 transport/correctness 样本）
    assert engine.get_underperforming_tools() == []
    stats = engine.get_tool_stats()
    assert stats["call_events"] == 10


def test_prefer_task_correctness_when_enough_samples(tmp_path):
    db = str(tmp_path / "tool_metrics.db")
    engine = ToolEvolutionEngine(db_path=db)
    # transport 全成功，但 task_correctness 全失败 → 应以 correctness 进候选
    for _ in range(10):
        engine.record_call(
            "mixed",
            transport_success=True,
            task_correctness=False,
        )
    under = engine.get_underperforming_tools()
    assert len(under) == 1
    assert under[0]["metric_kind"] == "task_correctness"
    assert under[0]["wilson_lb"] < engine.deprecation_threshold


def test_below_min_samples_not_candidate(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_TOOL_EVOLUTION_MIN_SAMPLES", "30")
    db = str(tmp_path / "tool_metrics.db")
    engine = ToolEvolutionEngine(db_path=db)
    _seed_transport_failures(engine, n=10)
    assert engine.get_underperforming_tools() == []
