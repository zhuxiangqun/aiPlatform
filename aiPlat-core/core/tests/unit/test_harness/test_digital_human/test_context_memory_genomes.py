"""context.layer_budget.v1 / memory.compression_policy.v1 沙箱登记与回执。"""
from __future__ import annotations

from core.apps.digital_human.service.context_memory_genomes import (
    CONTEXT_LAYER_BUDGET_GENOME_ID,
    MEMORY_COMPRESSION_POLICY_GENOME_ID,
    load_context_layer_gene_receipt,
    load_memory_compression_gene_receipt,
    propose_context_layer_budget_genes,
    propose_memory_compression_policy_genes,
    register_context_layer_budget_genome,
    register_memory_compression_policy_genome,
)
from core.apps.digital_human.service.evolution_proposals import (
    STATUS_APPLIED,
    STATUS_HUMAN_GATE,
    _clear_proposals_for_tests,
    decide_evolution_proposal,
    rollback_evolution_proposal,
)
from core.apps.digital_human.service.factory_agent_genome import list_lifeform_genome_briefs
from core.harness.evo_compute.skill_assembly import (
    build_context_skill_assembly,
    build_memory_skill_assembly,
)


def test_context_and_memory_sandbox_genomes(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()

    assert register_context_layer_budget_genome(persist=True).get("ok") is True
    assert register_memory_compression_policy_genome(persist=True).get("ok") is True

    ctx = propose_context_layer_budget_genes(
        tenant_id="default",
        genes={
            "layer_budget_tier": "balanced",
            "truncate_policy": "soft",
            "apply_scope": "receipt_only",
        },
    )
    assert ctx.get("ok") is True
    ctx_row = ctx.get("proposal") or {}
    assert ctx_row.get("kind") == "context_genome"
    assert ctx_row.get("status") == STATUS_HUMAN_GATE

    decided = decide_evolution_proposal(
        decision="approve",
        proposal_id=str(ctx_row.get("id") or ""),
        actor="test",
    )
    assert decided.get("ok") is True
    assert decided.get("production_model_changed") is False
    assert (decided.get("proposal") or {}).get("status") == STATUS_APPLIED
    receipt = load_context_layer_gene_receipt(tenant_id="default")
    assert receipt is not None
    assert receipt.get("sandbox_only") is True
    assert receipt.get("genes", {}).get("layer_budget_tier") == "balanced"

    mem = propose_memory_compression_policy_genes(
        tenant_id="default",
        genes={
            "compression_aggressiveness": "conservative",
            "apply_scope": "receipt_only",
        },
    )
    mem_row = mem.get("proposal") or {}
    assert mem_row.get("kind") == "memory_genome"
    decided_m = decide_evolution_proposal(
        decision="approve",
        proposal_id=str(mem_row.get("id") or ""),
        actor="test",
    )
    assert decided_m.get("ok") is True
    assert load_memory_compression_gene_receipt(tenant_id="default") is not None

    assert build_context_skill_assembly().get("genes_ref") == CONTEXT_LAYER_BUDGET_GENOME_ID
    assert build_memory_skill_assembly().get("genes_ref") == MEMORY_COMPRESSION_POLICY_GENOME_ID

    by_id = {b.get("genome_id"): b for b in list_lifeform_genome_briefs()}
    assert by_id[CONTEXT_LAYER_BUDGET_GENOME_ID].get("registered") is True
    assert by_id[MEMORY_COMPRESSION_POLICY_GENOME_ID].get("registered") is True

    rolled = rollback_evolution_proposal(
        proposal_id=str(ctx_row.get("id") or ""),
        actor="test",
        reason="unit",
    )
    assert rolled.get("ok") is True
    assert load_context_layer_gene_receipt(tenant_id="default") is None
