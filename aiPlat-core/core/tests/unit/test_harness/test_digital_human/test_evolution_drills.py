"""EV19 回滚演练证据挂钩 + Neg-PL + Facade Neg-UM 默认。"""
from __future__ import annotations

from core.api import core_facade as facade
from core.apps.digital_human.service.evolution_drills import (
    _clear_drills_for_tests,
    evolution_drill_ops_summary,
    list_evolution_drills,
    run_and_record_rollback_drill,
)
from core.harness.evo_compute.budget import approve_budget, clear_budget_for_tests
from core.harness.evo_compute.genome_registry import clear_registry_for_tests
from core.harness.evo_compute.partition_guard import assert_partition_role
from core.harness.evo_compute.pilots import register_pilot_genomes
from core.harness.evo_compute.safety import clear_safety_for_tests


def test_run_and_record_rollback_drill(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_EVO_DRILL_EVIDENCE_DIR", str(tmp_path / "ev19_drills"))
    _clear_drills_for_tests()
    out = run_and_record_rollback_drill(
        candidate_id="ev19-unit-1",
        actor="tester",
        persist_evidence=True,
    )
    assert out["ok"] is True
    assert out["rollback_ok"] is True
    assert out["ev19_recorded"] is True
    assert out["production_write"] is False
    assert out["e5_claimed"] is False
    assert out.get("evidence_path")
    rows = list_evolution_drills(limit=5)
    assert any(r.get("drill_id") == out["drill_record"]["drill_id"] for r in rows)
    summary = evolution_drill_ops_summary()
    assert summary["count"] >= 1
    assert summary["latest"] is not None
    assert summary["within_sla"] is True


def test_neg_pl_search_must_not_use_holdout():
    bad = assert_partition_role(partition="holdout", role="search")
    assert bad["ok"] is False
    assert bad["code"] == "evo.partition_leak"
    bad2 = assert_partition_role(partition="regression", role="search")
    assert bad2["ok"] is False
    ok = assert_partition_role(partition="validate", role="search")
    assert ok["ok"] is True
    confirm = assert_partition_role(partition="holdout", role="confirm")
    assert confirm["ok"] is True


def test_facade_de_es_requires_experiment_by_default(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    clear_registry_for_tests()
    clear_budget_for_tests()
    clear_safety_for_tests()
    assert register_pilot_genomes(persist=False)["ok"] is True
    approve_budget(actor="test", persist=False)
    blocked = facade.run_evo_de_es_offline(
        genome_id="routing.weights.v1",
        population_size=4,
        generations=1,
        seed=1,
    )
    assert blocked["ok"] is False
    assert blocked["error"] == "evo.unmanaged_search"

    from core.apps.digital_human.service.evolution_experiments import (
        _clear_experiments_for_tests,
        create_evolution_experiment,
    )

    _clear_experiments_for_tests()
    exp = create_evolution_experiment(
        domain_id="D.exec",
        genome_id="routing.weights.v1",
        hypothesis="facade managed",
        budget_ref="budget.facade",
        evaluation_profile="p",
    )
    ok = facade.run_evo_de_es_offline(
        genome_id="routing.weights.v1",
        population_size=4,
        generations=1,
        seed=1,
        experiment_id=exp["experiment"]["experiment_id"],
    )
    assert ok["ok"] is True
    assert ok["unmanaged_search"] is False
