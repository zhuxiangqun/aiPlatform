"""consultant.persona.v1 登记 / 起草 / 人批回执。"""
from __future__ import annotations

from core.harness.digital_human.consultant_persona_genome import (
    CONSULTANT_PERSONA_GENOME_ID,
    draft_persona_genes_from_notes,
    load_persona_gene_receipt,
    propose_consultant_persona_genes,
    register_consultant_persona_genome,
)
from core.harness.digital_human.evolution_proposals import (
    STATUS_APPLIED,
    STATUS_HUMAN_GATE,
    _clear_proposals_for_tests,
    decide_evolution_proposal,
)
from core.harness.evo_compute.skill_assembly import (
    build_consultant_skill_assembly,
    build_factory_agent_skill_assembly,
)


def test_register_and_propose_persona_genome(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()
    notes = tmp_path / "memory" / "tenants" / "default" / "xiaozhu.md"
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text("# 笔记\n\n请精简一点回答。\n", encoding="utf-8")

    reg = register_consultant_persona_genome(persist=True)
    assert reg.get("ok") is True
    assert reg.get("genome_id") == CONSULTANT_PERSONA_GENOME_ID

    draft = draft_persona_genes_from_notes(tenant_id="default")
    assert draft["genes"]["answer_style"] == "concise"
    assert draft["genes"]["speech_register"] == "plain_speech"
    assert draft["production_model_changed"] is False

    prop = propose_consultant_persona_genes(tenant_id="default")
    assert prop.get("ok") is True
    row = prop.get("proposal") or {}
    assert row.get("kind") == "persona_genome"
    assert row.get("status") == STATUS_HUMAN_GATE

    decided = decide_evolution_proposal(
        decision="approve",
        proposal_id=str(row.get("id") or ""),
        actor="test",
    )
    assert decided.get("ok") is True
    assert decided.get("production_model_changed") is False
    assert (decided.get("proposal") or {}).get("status") == STATUS_APPLIED
    receipt = load_persona_gene_receipt(tenant_id="default")
    assert receipt is not None
    assert receipt.get("genes", {}).get("answer_style") == "concise"

    asm = build_consultant_skill_assembly(tenant_id="default")
    assert asm.get("ok") is True
    assert asm.get("genes_ref") == CONSULTANT_PERSONA_GENOME_ID
    assert asm.get("domain_id") == "D.interaction"

    factory = build_factory_agent_skill_assembly(
        agent_id="demo_agent",
        skill_ids=["demo_skill"],
    )
    assert factory.get("ok") is True
    assert factory.get("domain_id") == "D.factory"
    assert factory.get("genes_ref") == "factory.agent_profile.v1"
    assert factory.get("evolvable") is True
