"""进化实验台账 + Neg-HG/Neg-E5/Neg-UM 门禁。"""
from __future__ import annotations

from core.apps.digital_human.service.evolution_experiments import (
    _clear_experiments_for_tests,
    assert_production_express_allowed,
    assert_search_bound_to_experiment,
    create_evolution_experiment,
    list_evolution_experiments,
)
from core.apps.digital_human.service.evolution_status import get_evolution_status_snapshot


def test_create_and_list_experiment(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_experiments_for_tests()
    out = create_evolution_experiment(
        domain_id="D.exec",
        genome_id="routing.weights.v1",
        hypothesis="latency improves on holdout",
        budget_ref="budget.evo.exec.monthly",
        evaluation_profile="routing_replay_v1",
    )
    assert out["ok"] is True
    assert out["e5_claimed"] is False
    exp = out["experiment"]
    assert exp["experiment_id"]
    assert exp["honesty_locks"]["e5_claimed"] is False
    rows = list_evolution_experiments(limit=10)
    assert any(r.get("experiment_id") == exp["experiment_id"] for r in rows)

    snap = get_evolution_status_snapshot(limit=20)
    assert snap["experiment_stored_count"] >= 1
    assert any(
        (e.get("experiment_id") == exp["experiment_id"] and e.get("proxy") is False)
        for e in snap["experiments"]
    )


def test_reject_sealed_constitution(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_experiments_for_tests()
    out = create_evolution_experiment(
        domain_id="D.constitution",
        genome_id="x",
        hypothesis="nope",
        budget_ref="b",
        evaluation_profile="p",
    )
    assert out["ok"] is False
    assert out["reason"] == "domain_sealed"


def test_neg_um_unmanaged_search(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_experiments_for_tests()
    bad = assert_search_bound_to_experiment(experiment_id="")
    assert bad["ok"] is False
    assert bad["code"] == "evo.unmanaged_search"

    created = create_evolution_experiment(
        domain_id="D.exec",
        genome_id="routing.weights.v1",
        hypothesis="h",
        budget_ref="budget.1",
        evaluation_profile="p",
    )
    ok = assert_search_bound_to_experiment(
        experiment_id=created["experiment"]["experiment_id"]
    )
    assert ok["ok"] is True


def test_neg_hg_and_e5():
    hg = assert_production_express_allowed(status="HUMAN_GATE")
    assert hg["ok"] is False
    assert hg["code"] == "evo.human_gate_required"

    e5 = assert_production_express_allowed(status="APPROVED", e5_claimed=True)
    assert e5["ok"] is False
    assert e5["code"] == "evo.e5_claim_forbidden"

    expired = assert_production_express_allowed(
        status="APPROVED",
        approval_expires_at=1,
        now=10,
    )
    assert expired["ok"] is False
    assert expired["code"] == "evo.human_gate_required"

    ok = assert_production_express_allowed(
        status="APPROVED",
        approval_expires_at=9999999999,
        now=10,
    )
    assert ok["ok"] is True


def test_search_path_require_experiment(monkeypatch, tmp_path):
    """allow_unmanaged_search=False 时无实验 → evo.unmanaged_search。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_experiments_for_tests()
    from core.harness.evo_compute.budget import approve_budget, clear_budget_for_tests
    from core.harness.evo_compute.genome_registry import clear_registry_for_tests
    from core.harness.evo_compute.orchestrator import run_de_es_offline
    from core.harness.evo_compute.pilots import register_pilot_genomes
    from core.harness.evo_compute.safety import clear_safety_for_tests

    clear_registry_for_tests()
    clear_budget_for_tests()
    clear_safety_for_tests()
    assert register_pilot_genomes(persist=False)["ok"] is True
    approve_budget(actor="test", persist=False)

    blocked = run_de_es_offline(
        genome_id="routing.weights.v1",
        population_size=4,
        generations=1,
        seed=1,
        allow_unmanaged_search=False,
    )
    assert blocked["ok"] is False
    assert blocked["error"] == "evo.unmanaged_search"
    assert blocked["unmanaged_search"] is True

    created = create_evolution_experiment(
        domain_id="D.exec",
        genome_id="routing.weights.v1",
        hypothesis="managed search",
        budget_ref="budget.managed",
        evaluation_profile="p",
    )
    ok = run_de_es_offline(
        genome_id="routing.weights.v1",
        population_size=4,
        generations=1,
        seed=1,
        experiment_id=created["experiment"]["experiment_id"],
        allow_unmanaged_search=False,
    )
    assert ok["ok"] is True
    assert ok["unmanaged_search"] is False
    assert ok["experiment_bind"]["ok"] is True


def test_canary_global_router_requires_hg():
    """use_global_router 生产写路径：未人批 / E5 宣称被拒。"""
    from core.harness.evo_compute.canary_bridge import request_evo_canary_cutover

    e5 = request_evo_canary_cutover(
        candidate_id="hg-e5",
        skill_name="evo.hg.e5",
        e5_claimed=True,
        use_global_router=False,
    )
    assert e5["ok"] is False
    assert e5["error"] == "evo.e5_claim_forbidden"

    blocked = request_evo_canary_cutover(
        candidate_id="hg-draft",
        skill_name="evo.hg.draft",
        from_status="draft",
        use_global_router=True,
    )
    assert blocked["ok"] is False
    assert blocked["error"] == "evo.human_gate_required"
    assert blocked["production_write"] is False
    assert blocked["cutover"] is False
