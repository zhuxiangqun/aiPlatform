"""factory.agent_profile.v1 登记 / 人批回执 / 装配。"""
from __future__ import annotations

from core.harness.digital_human.evolution_proposals import (
    STATUS_APPLIED,
    STATUS_HUMAN_GATE,
    _clear_proposals_for_tests,
    decide_evolution_proposal,
    rollback_evolution_proposal,
)
from core.harness.digital_human.factory_agent_genome import (
    FACTORY_AGENT_PROFILE_GENOME_ID,
    lifeform_genome_brief_line,
    list_lifeform_genome_briefs,
    load_factory_profile_receipt,
    propose_factory_agent_profile,
    register_factory_agent_profile_genome,
)
from core.harness.evo_compute.skill_assembly import build_factory_agent_skill_assembly


def test_register_propose_apply_rollback_factory_genome(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()

    reg = register_factory_agent_profile_genome(persist=True)
    assert reg.get("ok") is True
    assert reg.get("genome_id") == FACTORY_AGENT_PROFILE_GENOME_ID

    prop = propose_factory_agent_profile(
        agent_id="demo_gen_agent",
        skill_ids=["skill_a"],
        genes={
            "tool_policy": "readonly",
            "skill_assembly_mode": "declared_only",
            "hitl_default": "require_human_gate",
        },
        tenant_id="default",
    )
    assert prop.get("ok") is True
    row = prop.get("proposal") or {}
    assert row.get("kind") == "factory_genome"
    assert row.get("status") == STATUS_HUMAN_GATE

    decided = decide_evolution_proposal(
        decision="approve",
        proposal_id=str(row.get("id") or ""),
        actor="test",
    )
    assert decided.get("ok") is True
    assert decided.get("production_model_changed") is False
    assert (decided.get("proposal") or {}).get("status") == STATUS_APPLIED

    receipt = load_factory_profile_receipt(agent_id="demo_gen_agent")
    assert receipt is not None
    assert receipt.get("genes", {}).get("tool_policy") == "readonly"
    assert "skill_a" in (receipt.get("skill_ids") or [])

    asm = build_factory_agent_skill_assembly(
        agent_id="demo_gen_agent",
        skill_ids=["skill_a"],
    )
    assert asm.get("ok") is True
    assert asm.get("genes_ref") == FACTORY_AGENT_PROFILE_GENOME_ID
    assert asm.get("evolvable") is True

    rolled = rollback_evolution_proposal(
        proposal_id=str(row.get("id") or ""),
        actor="test",
        reason="unit",
    )
    assert rolled.get("ok") is True
    assert load_factory_profile_receipt(agent_id="demo_gen_agent") is None

    briefs = list_lifeform_genome_briefs()
    assert any(
        b.get("genome_id") == FACTORY_AGENT_PROFILE_GENOME_ID and b.get("registered")
        for b in briefs
    )
    line = lifeform_genome_brief_line()
    assert "生命体基因座" in line
    assert "factory" in line or "已登记" in line
