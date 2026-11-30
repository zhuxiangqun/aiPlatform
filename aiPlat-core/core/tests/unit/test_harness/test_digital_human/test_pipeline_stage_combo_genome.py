"""pipeline.stage_combo.v1 沙箱登记与人批回执。"""
from __future__ import annotations

from core.apps.digital_human.service.evolution_proposals import (
    STATUS_APPLIED,
    STATUS_HUMAN_GATE,
    _clear_proposals_for_tests,
    decide_evolution_proposal,
    rollback_evolution_proposal,
)
from core.apps.digital_human.service.factory_agent_genome import list_lifeform_genome_briefs
from core.apps.digital_human.service.pipeline_stage_combo_genome import (
    PIPELINE_STAGE_COMBO_GENOME_ID,
    load_stage_combo_gene_receipt,
    propose_pipeline_stage_combo_genes,
    register_pipeline_stage_combo_genome,
)
from core.harness.evo_compute.skill_assembly import build_exec_skill_assembly


def test_pipeline_stage_combo_receipt_only(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()

    reg = register_pipeline_stage_combo_genome(persist=True)
    assert reg.get("ok") is True
    assert reg.get("genome_id") == PIPELINE_STAGE_COMBO_GENOME_ID
    fields = {f["name"] for f in (reg.get("genome") or {}).get("fields") or []}
    assert "combo_mode" in fields
    assert "search_breadth" in fields

    prop = propose_pipeline_stage_combo_genes(
        tenant_id="default",
        genes={
            "combo_mode": "ga_search",
            "search_breadth": "medium",
            "apply_scope": "receipt_only",
        },
    )
    assert prop.get("ok") is True
    row = prop.get("proposal") or {}
    assert row.get("kind") == "stage_combo_genome"
    assert row.get("status") == STATUS_HUMAN_GATE

    decided = decide_evolution_proposal(
        decision="approve",
        proposal_id=str(row.get("id") or ""),
        actor="test",
    )
    assert decided.get("ok") is True
    assert decided.get("production_model_changed") is False
    assert (decided.get("proposal") or {}).get("status") == STATUS_APPLIED

    receipt = load_stage_combo_gene_receipt(tenant_id="default")
    assert receipt is not None
    assert receipt.get("sandbox_only") is True
    assert receipt.get("genes", {}).get("combo_mode") == "ga_search"
    assert "Pipeline" in str(receipt.get("note") or "")

    asm = build_exec_skill_assembly(tenant_id="default")
    assert asm.get("ok") is True
    assert asm.get("genes_ref") == PIPELINE_STAGE_COMBO_GENOME_ID
    assert asm.get("domain_id") == "D.exec"

    by_id = {b.get("genome_id"): b for b in list_lifeform_genome_briefs()}
    assert by_id[PIPELINE_STAGE_COMBO_GENOME_ID].get("registered") is True

    rolled = rollback_evolution_proposal(
        proposal_id=str(row.get("id") or ""),
        actor="test",
        reason="unit",
    )
    assert rolled.get("ok") is True
    assert load_stage_combo_gene_receipt(tenant_id="default") is None
