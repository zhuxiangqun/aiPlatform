"""EV02 expired/superseded + EV03 ports + honesty + EV04/EV07/EV15。"""
from __future__ import annotations

from core.apps.digital_human.service.evolution_proposals import (
    STATUS_APPROVED,
    STATUS_EXPIRED,
    STATUS_SUPERSEDED,
    _clear_proposals_for_tests,
    create_evolution_proposal,
    expire_evolution_proposal,
    supersede_evolution_proposal,
)
from core.harness.evo_compute.fitness import fitness_vector_fields, rank_candidates
from core.harness.evo_compute.genome_registry import register_genome
from core.apps.evaluation.evo_compute_holdout import resolve_claim_eligible
from core.harness.evo_compute.honesty import honesty_locks, with_honesty_locks
from core.harness.evo_compute.ports import (
    ApplyPort,
    EvaluatePort,
    GenomePort,
    ports_contract_summary,
)
from core.harness.evo_compute.status import (
    advance_candidate_status,
    expire_approved_candidate,
    supersede_approved_candidate,
)
from core.harness.evo_compute.stub_host import StubHostAdapter


def test_expire_and_supersede():
    exp = expire_approved_candidate(
        candidate_id="c-exp",
        approval_expires_at=1,
        now=100,
    )
    assert exp["ok"] is True
    assert exp["status"] == "expired"
    assert exp.get("honesty_locks", {}).get("e5_claimed") is False

    still = expire_approved_candidate(
        candidate_id="c-ok",
        approval_expires_at=9999999999,
        now=100,
    )
    assert still["expired"] is False

    sup = supersede_approved_candidate(candidate_id="c-old", actor="platform-oncall")
    assert sup["ok"] is True
    assert sup["status"] == "superseded"

    # expired → human_gate 可重回人批
    back = advance_candidate_status(
        candidate_id="c-exp2",
        from_status="expired",
        to_status="human_gate",
        actor="platform-oncall",
    )
    assert back["ok"] is True


def test_stub_adapter_satisfies_ports():
    adapter = StubHostAdapter()
    assert isinstance(adapter, GenomePort)
    assert isinstance(adapter, EvaluatePort)
    assert isinstance(adapter, ApplyPort)
    summary = ports_contract_summary()
    assert summary["ev14_certified"] is False
    assert "GenomePort" in summary["ports"]


def test_honesty_locks_helper():
    locks = honesty_locks()
    assert locks["e5_claimed"] is False
    assert locks["certified"] is False
    wrapped = with_honesty_locks({"ok": True, "production_write": False})
    assert wrapped["honesty_locks"]["claim_eligible"] is False
    assert "e5_claimed" in wrapped


def test_resolve_claim_eligible_ev07():
    assert resolve_claim_eligible(source="dataset", significant=True) is True
    assert resolve_claim_eligible(source="dataset_v1", significant=True) is True
    assert resolve_claim_eligible(source="surrogate", significant=True) is False
    assert resolve_claim_eligible(source="dataset", significant=False) is False
    assert resolve_claim_eligible(source="unavailable", significant=True, available=False) is False


def test_fitness_vector_and_rank_honesty():
    fields = fitness_vector_fields()
    assert "quality" in fields["maximize"]
    assert "safety_violations" in fields["minimize"]
    ranked = rank_candidates(
        [
            {
                "candidate_id": "a",
                "fitness": {
                    "quality": 0.9,
                    "cost": 0.1,
                    "latency_p95_ms": 100,
                    "safety_violations": 0,
                    "policy_violations": 0,
                },
            }
        ]
    )
    assert ranked["ok"] is True
    assert ranked["claim_eligible"] is False
    assert ranked["honesty_locks"]["e5_claimed"] is False
    assert "fitness_vector" in ranked


def test_register_genome_domain_id_warning():
    out = register_genome(
        {
            "genome_id": "test.warn.domain.v1",
            "target": "unit-test",
            "representation": "kv",
            "fields": [{"name": "x", "type": "float"}],
            "owner": "platform-oncall",
            "evaluation_profile": "sandbox",
            "rollback": "versioned_config",
            "mutable": True,
        },
        persist=False,
    )
    assert out["ok"] is True
    assert "domain_id_missing" in out.get("warnings", [])
    assert out.get("honesty_locks", {}).get("claim_eligible") is False


def test_dh_expire_supersede():
    _clear_proposals_for_tests()
    created = create_evolution_proposal(
        kind="pilot_config",
        title="ttl-test",
        summary="expire/supersede unit",
        payload={"genome_id": "routing.weights.v1"},
        status=STATUS_APPROVED,
    )
    assert created.get("ok") is True
    pid = str(created["proposal"]["id"])
    # 直接写过期时间：再读出后用 expire helper
    from core.apps.digital_human.service.evolution_proposals import _update_proposal

    def _set_ttl(obj):
        obj["status"] = STATUS_APPROVED
        obj["approval_expires_at"] = 1

    _update_proposal(pid, _set_ttl)
    exp = expire_evolution_proposal(proposal_id=pid, now=100, actor="system")
    assert exp["ok"] is True
    assert exp["expired"] is True
    assert exp["status"] == STATUS_EXPIRED

    created2 = create_evolution_proposal(
        kind="pilot_config",
        title="sup-test",
        summary="supersede unit",
        payload={"genome_id": "routing.weights.v1"},
        status=STATUS_APPROVED,
    )
    pid2 = str(created2["proposal"]["id"])

    def _approve(obj):
        obj["status"] = STATUS_APPROVED
        obj["approval_expires_at"] = 9999999999

    _update_proposal(pid2, _approve)
    sup = supersede_evolution_proposal(proposal_id=pid2, actor="platform-oncall")
    assert sup["ok"] is True
    assert sup["status"] == STATUS_SUPERSEDED
