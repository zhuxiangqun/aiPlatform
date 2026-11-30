"""fde.evidence_order.v1 / eval.retest_policy.v1 登记与人批回执。"""
from __future__ import annotations

from core.apps.digital_human.service.eval_retest_genome import (
    EVAL_RETEST_POLICY_GENOME_ID,
    load_eval_retest_gene_receipt,
    propose_eval_retest_policy_genes,
    register_eval_retest_policy_genome,
)
from core.apps.digital_human.service.evolution_optimize import (
    build_eval_remediation_plan,
    build_fde_completion_plan,
)
from core.apps.digital_human.service.evolution_proposals import (
    STATUS_APPLIED,
    STATUS_HUMAN_GATE,
    _clear_proposals_for_tests,
    decide_evolution_proposal,
    rollback_evolution_proposal,
)
from core.apps.digital_human.service.factory_agent_genome import list_lifeform_genome_briefs
from core.apps.digital_human.service.fde_evidence_genome import (
    FDE_EVIDENCE_ORDER_GENOME_ID,
    load_fde_evidence_gene_receipt,
    propose_fde_evidence_order_genes,
    register_fde_evidence_order_genome,
)
from core.harness.evo_compute.skill_assembly import (
    build_eval_skill_assembly,
    build_fde_skill_assembly,
)


def test_fde_and_eval_genomes_apply_and_reorder(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()

    assert register_fde_evidence_order_genome(persist=True).get("ok") is True
    assert register_eval_retest_policy_genome(persist=True).get("ok") is True

    fde_prop = propose_fde_evidence_order_genes(
        tenant_id="default",
        genes={
            "order_policy": "risk_first",
            "checklist_strictness": "require_human_tick",
            "signoff_gate": "manual_only",
        },
    )
    assert fde_prop.get("ok") is True
    fde_row = fde_prop.get("proposal") or {}
    assert fde_row.get("kind") == "fde_genome"
    assert fde_row.get("status") == STATUS_HUMAN_GATE

    decided_fde = decide_evolution_proposal(
        decision="approve",
        proposal_id=str(fde_row.get("id") or ""),
        actor="test",
    )
    assert decided_fde.get("ok") is True
    assert decided_fde.get("production_model_changed") is False
    assert (decided_fde.get("proposal") or {}).get("status") == STATUS_APPLIED
    receipt = load_fde_evidence_gene_receipt(tenant_id="default")
    assert receipt is not None
    assert receipt.get("genes", {}).get("order_policy") == "risk_first"

    plan = build_fde_completion_plan(
        ["scope.phase", "risk.blocker", "other"],
        tenant_id="default",
    )
    assert plan[0]["step_id"] == "risk.blocker"
    assert plan[0]["order_policy"] == "risk_first"

    asm = build_fde_skill_assembly(tenant_id="default")
    assert asm.get("genes_ref") == FDE_EVIDENCE_ORDER_GENOME_ID
    assert asm.get("domain_id") == "D.fde"

    eval_prop = propose_eval_retest_policy_genes(
        tenant_id="default",
        genes={
            "fill_priority": "holdout_first",
            "candidate_mode": "draft_only",
            "auto_apply_fill": "never",
        },
    )
    assert eval_prop.get("ok") is True
    eval_row = eval_prop.get("proposal") or {}
    assert eval_row.get("kind") == "eval_genome"

    decided_eval = decide_evolution_proposal(
        decision="approve",
        proposal_id=str(eval_row.get("id") or ""),
        actor="test",
    )
    assert decided_eval.get("ok") is True
    assert load_eval_retest_gene_receipt(tenant_id="default") is not None

    rem = build_eval_remediation_plan(
        ["cap.a", "holdout.x", "cap.b"],
        tenant_id="default",
    )
    assert rem[0]["capability_id"] == "holdout.x"
    assert rem[0]["fill_priority"] == "holdout_first"

    eval_asm = build_eval_skill_assembly(tenant_id="default")
    assert eval_asm.get("genes_ref") == EVAL_RETEST_POLICY_GENOME_ID

    briefs = list_lifeform_genome_briefs()
    by_id = {b.get("genome_id"): b for b in briefs}
    assert FDE_EVIDENCE_ORDER_GENOME_ID in by_id
    assert EVAL_RETEST_POLICY_GENOME_ID in by_id
    assert by_id[FDE_EVIDENCE_ORDER_GENOME_ID].get("registered") is True
    assert by_id[EVAL_RETEST_POLICY_GENOME_ID].get("registered") is True

    rolled = rollback_evolution_proposal(
        proposal_id=str(fde_row.get("id") or ""),
        actor="test",
        reason="unit",
    )
    assert rolled.get("ok") is True
    assert load_fde_evidence_gene_receipt(tenant_id="default") is None
