"""memory_evolve / context_evolve：仅回执，不改生产路径。"""
from __future__ import annotations

from core.apps.digital_human.service.domain_evolution_bridge import (
    apply_domain_evolution_proposal,
    propose_context_evolve,
    propose_memory_evolve,
)
from core.apps.digital_human.service.evolution_goals import (
    GOAL_CONTEXT_BUS,
    GOAL_MEMORY_COMPRESSION,
    measure_evolution_goal,
)
from core.apps.digital_human.service.evolution_proposals import (
    STATUS_APPLIED,
    _clear_proposals_for_tests,
    decide_evolution_proposal,
)
from core.harness.knowledge.context_bus import (
    _clear_context_bus_diagnostics_for_tests,
    record_context_bus_diagnostics,
)


def test_memory_and_context_baseline_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_context_bus_diagnostics_for_tests()
    mem = measure_evolution_goal(GOAL_MEMORY_COMPRESSION)
    assert mem["goal_id"] == GOAL_MEMORY_COMPRESSION
    assert mem.get("e5_claimed") is False
    assert mem.get("auto_apply") is False
    # 无压缩样本 → 缺测
    assert mem.get("baseline_missing") is True
    ctx = measure_evolution_goal(GOAL_CONTEXT_BUS)
    assert ctx["goal_id"] == GOAL_CONTEXT_BUS
    assert ctx.get("baseline_missing") is True


def test_context_measure_after_diagnostics(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_context_bus_diagnostics_for_tests()
    record_context_bus_diagnostics({"layer_a": "ok", "layer_b": "ok", "layer_c": "error: x"})
    record_context_bus_diagnostics({"layer_a": "ok", "layer_b": "ok"})
    m = measure_evolution_goal(GOAL_CONTEXT_BUS)
    assert m.get("baseline_missing") is False
    assert float(m.get("value") or 0) > 0
    assert m.get("e5_claimed") is False


def test_memory_context_propose_and_apply_receipt_only(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()
    _clear_context_bus_diagnostics_for_tests()
    created = propose_memory_evolve(
        reason="test",
        value=0.1,
        threshold=0.3,
        suggested_action="检查压缩",
    )
    assert created["ok"] is True
    pid = created["proposal"]["id"]
    assert created["proposal"]["payload"].get("expected_benefit")
    decided = decide_evolution_proposal(decision="approve", proposal_id=pid, actor="tester")
    assert decided["ok"] is True
    assert decided["proposal"]["status"] == STATUS_APPLIED
    assert decided["proposal"].get("production_model_changed") is not True
    apply = decided.get("apply_result") or apply_domain_evolution_proposal(decided["proposal"])
    assert apply.get("applied") is True
    assert apply.get("production_write") is False
    assert apply.get("e5_claimed") is False

    _clear_proposals_for_tests()
    c2 = propose_context_evolve(reason="test", value=0.5, threshold=0.85)
    assert c2["ok"] is True
    d2 = decide_evolution_proposal(
        decision="approve",
        proposal_id=c2["proposal"]["id"],
        actor="tester",
    )
    assert d2["ok"] is True
    assert d2["proposal"]["status"] == STATUS_APPLIED
    assert d2["proposal"].get("production_model_changed") is not True
