"""meta_agent 同步失败信号收集（无 asyncio.run 泄漏）。"""

from __future__ import annotations

from typing import Any, Dict, List


def test_collect_failure_signals_uses_pipeline_store(monkeypatch):
    """有失败 run 时返回列表；不调用 asyncio.run。"""
    import core.harness.meta.meta_agent as ma

    class _Store:
        def list_recent_runs(self, limit: int = 50) -> List[Dict[str, Any]]:
            return [
                {"status": "failed", "run_id": "a"},
                {"status": "succeeded", "run_id": "b"},
                {"result_status": "error", "run_id": "c"},
            ]

    monkeypatch.setattr(
        "core.harness.execution.pipeline_run_store.get_pipeline_run_store",
        lambda: _Store(),
    )
    agent = ma.MetaAgent(days=7)
    rows = agent._collect_failure_signals()
    assert len(rows) == 2
    assert {r["run_id"] for r in rows} == {"a", "c"}


def test_analyze_baseline_when_no_signals(monkeypatch):
    """无失败/低健康 → baseline 建议。"""
    import core.harness.meta.meta_agent as ma

    class _Store:
        def list_recent_runs(self, limit: int = 50) -> List[Dict[str, Any]]:
            return [{"status": "succeeded"}]

    monkeypatch.setattr(
        "core.harness.execution.pipeline_run_store.get_pipeline_run_store",
        lambda: _Store(),
    )
    monkeypatch.setattr(ma.MetaAgent, "_collect_health_signals", lambda self: {})
    suggestions = ma.MetaAgent().analyze(days=3)
    assert suggestions
    assert suggestions[0].area == "baseline"
