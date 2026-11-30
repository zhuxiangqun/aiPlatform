"""consultant.persona.v1 登记 / 起草 / 人批回执。"""
from __future__ import annotations

from core.apps.digital_human.service.consultant_persona_genome import (
    CONSULTANT_PERSONA_GENOME_ID,
    consultant_persona_genome_spec,
    draft_persona_genes_from_notes,
    load_persona_gene_receipt,
    propose_consultant_persona_genes,
    register_consultant_persona_genome,
)
from core.apps.digital_human.service.evolution_proposals import (
    STATUS_APPLIED,
    STATUS_HUMAN_GATE,
    _clear_proposals_for_tests,
    decide_evolution_proposal,
)
from core.harness.evo_compute.skill_assembly import (
    build_consultant_skill_assembly,
    build_factory_agent_skill_assembly,
)


def test_draft_tool_policy_from_notes(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    notes = tmp_path / "memory" / "tenants" / "default" / "xiaozhu.md"
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text("# 笔记\n\n可以查状态，别改配置。\n", encoding="utf-8")
    draft = draft_persona_genes_from_notes(tenant_id="default")
    assert draft["genes"]["tool_policy"] == "status_readonly"

    notes.write_text("# 笔记\n\n允许工具调用和进化提案。\n", encoding="utf-8")
    draft2 = draft_persona_genes_from_notes(tenant_id="default")
    assert draft2["genes"]["tool_policy"] == "evolution_ops"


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
    assert draft["genes"]["tool_policy"] == "none"
    assert draft["production_model_changed"] is False

    assert "tool_policy" in {
        f["name"] for f in (reg.get("genome") or {}).get("fields") or []
    }
    assert "tool_policy" in {
        f["name"] for f in consultant_persona_genome_spec()["fields"]
    }
    assert "must_not_rewrite_control_profile" in (
        consultant_persona_genome_spec().get("constraints") or []
    )

    prop = propose_consultant_persona_genes(
        tenant_id="default",
        genes={
            "answer_style": "concise",
            "name_preference": "menu_first",
            "speech_register": "plain_speech",
            "tool_policy": "status_readonly",
        },
    )
    assert prop.get("ok") is True
    row = prop.get("proposal") or {}
    assert row.get("kind") == "persona_genome"
    assert row.get("status") == STATUS_HUMAN_GATE
    assert (row.get("payload") or {}).get("genes", {}).get("tool_policy") == (
        "status_readonly"
    )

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
    assert receipt.get("genes", {}).get("tool_policy") == "status_readonly"
    assert "ControlProfile" in str(receipt.get("note") or "")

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
