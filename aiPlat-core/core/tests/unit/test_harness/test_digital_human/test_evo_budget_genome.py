"""evo.budget_limits.v1 草案登记与人批回执。"""
from __future__ import annotations

from core.apps.digital_human.service.evo_budget_genome import (
    EVO_BUDGET_LIMITS_GENOME_ID,
    load_evo_budget_gene_receipt,
    propose_evo_budget_limits_genes,
    register_evo_budget_limits_genome,
)
from core.apps.digital_human.service.evolution_proposals import (
    STATUS_APPLIED,
    STATUS_HUMAN_GATE,
    _clear_proposals_for_tests,
    decide_evolution_proposal,
    rollback_evolution_proposal,
)
from core.apps.digital_human.service.factory_agent_genome import list_lifeform_genome_briefs
from core.harness.evo_compute.budget import get_budget_policy
from core.harness.evo_compute.skill_assembly import build_evolution_skill_assembly


def test_evo_budget_limits_receipt_only(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()

    reg = register_evo_budget_limits_genome(persist=True)
    assert reg.get("ok") is True
    assert reg.get("genome_id") == EVO_BUDGET_LIMITS_GENOME_ID
    fields = {f["name"] for f in (reg.get("genome") or {}).get("fields") or []}
    assert "budget_tier" in fields

    before = get_budget_policy()
    assert before.get("approved") is False

    prop = propose_evo_budget_limits_genes(
        tenant_id="default",
        genes={"budget_tier": "standard", "apply_scope": "receipt_only"},
    )
    assert prop.get("ok") is True
    row = prop.get("proposal") or {}
    assert row.get("kind") == "budget_genome"
    assert row.get("status") == STATUS_HUMAN_GATE

    decided = decide_evolution_proposal(
        decision="approve",
        proposal_id=str(row.get("id") or ""),
        actor="test",
    )
    assert decided.get("ok") is True
    assert decided.get("production_model_changed") is False
    assert (decided.get("proposal") or {}).get("status") == STATUS_APPLIED

    receipt = load_evo_budget_gene_receipt(tenant_id="default")
    assert receipt is not None
    assert receipt.get("sandbox_only") is True
    assert receipt.get("budget_approved") is False
    assert receipt.get("genes", {}).get("budget_tier") == "standard"
    assert "set_budget_policy" in str(receipt.get("note") or "")

    after = get_budget_policy()
    assert after.get("approved") is False
    assert after.get("policy", {}).get("approved") is False

    asm = build_evolution_skill_assembly(tenant_id="default")
    assert asm.get("ok") is True
    assert asm.get("genes_ref") == EVO_BUDGET_LIMITS_GENOME_ID
    assert asm.get("domain_id") == "D.evolution"

    by_id = {b.get("genome_id"): b for b in list_lifeform_genome_briefs()}
    assert by_id[EVO_BUDGET_LIMITS_GENOME_ID].get("registered") is True

    rolled = rollback_evolution_proposal(
        proposal_id=str(row.get("id") or ""),
        actor="test",
        reason="unit",
    )
    assert rolled.get("ok") is True
    assert load_evo_budget_gene_receipt(tenant_id="default") is None
