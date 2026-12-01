"""Phase 0 / G0 最小套件与门槛门。

覆盖：genome 登记、离线评估、Pareto 排名、状态机含 human_gate、基线诚实锁；
slice-2：三试点、预算/安全（未签字）、夹具回放、出口就绪诚实锁。
不宣称 E2 / L4 / 认证 / 生产写入。
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from core.apps.evaluation.evo_compute_baseline import (
    evaluate_closed_loop_baseline_gate,
    run_closed_loop_baseline_suite,
)
from core.harness.evo_compute.budget import (
    check_budget,
    clear_budget_for_tests,
    get_budget_policy,
)
from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g0_exit_readiness
from core.harness.evo_compute.fitness import rank_candidates
from core.harness.evo_compute.genome_registry import (
    clear_registry_for_tests,
    get_genome,
    register_genome,
)
from core.harness.evo_compute.pilots import register_pilot_genomes
from core.harness.evo_compute.replay import replay_candidate_offline
from core.harness.evo_compute.safety import clear_safety_for_tests, get_safety_boundary
from core.harness.evo_compute.sandbox import evaluate_candidate_offline
from core.harness.evo_compute.status import advance_candidate_status, default_happy_path


def _pilot_genome() -> Dict[str, Any]:
    return {
        "genome_id": "routing.weights.g0_pilot",
        "target": "execution.routing",
        "representation": "continuous_vector",
        "fields": [
            {"name": "semantic_weight", "type": "float", "min": 0.0, "max": 1.0},
            {"name": "cost_weight", "type": "float", "min": 0.0, "max": 1.0},
        ],
        "constraints": ["sum(semantic_weight, cost_weight) == 1.0"],
        "owner": "platform-oncall",
        "evaluation_profile": "routing_replay_v1",
        "rollback": "versioned_config",
        "risk_class": "low",
        "mutable": True,
    }


def run_evo_compute_g0_suite() -> Dict[str, Any]:
    """G0 最小可用套件（含 slice-2 试点/预算/安全/回放）。"""
    clear_registry_for_tests()
    clear_budget_for_tests()
    clear_safety_for_tests()
    cases: list = []

    # 1. genome register
    reg = register_genome(_pilot_genome(), persist=False)
    cases.append({"id": "genome_register", "pass": bool(reg.get("ok"))})

    got = get_genome("routing.weights.g0_pilot")
    cases.append({"id": "genome_get", "pass": bool(got.get("ok"))})

    # 2. offline evaluate one candidate
    ev = evaluate_candidate_offline(
        genome_id="routing.weights.g0_pilot",
        candidate_id="g0-cand-1",
        genes={"semantic_weight": 0.6, "cost_weight": 0.4},
        fitness={
            "quality": 0.8,
            "cost_usd": 0.02,
            "latency_p95_ms": 120,
            "safety_violations": 0,
            "policy_violations": 0,
            "evidence_coverage": 0.9,
            "confidence": 0.85,
        },
        seed=42,
        persist_evidence=False,
    )
    cases.append(
        {
            "id": "sandbox_evaluate_ranked",
            "pass": bool(ev.get("ok"))
            and ev.get("status") == "ranked"
            and ev.get("production_write") is False,
        }
    )

    # 3. Pareto → ranked with hard constraint
    ranked = rank_candidates(
        [
            {
                "candidate_id": "a",
                "fitness": {
                    "quality": 0.9,
                    "cost_usd": 0.05,
                    "latency_p95_ms": 100,
                    "safety_violations": 0,
                    "policy_violations": 0,
                    "evidence_coverage": 0.8,
                    "confidence": 0.7,
                },
            },
            {
                "candidate_id": "b",
                "fitness": {
                    "quality": 0.7,
                    "cost_usd": 0.01,
                    "latency_p95_ms": 80,
                    "safety_violations": 0,
                    "policy_violations": 0,
                    "evidence_coverage": 0.95,
                    "confidence": 0.9,
                },
            },
            {
                "candidate_id": "bad",
                "fitness": {
                    "quality": 0.99,
                    "cost_usd": 0.0,
                    "latency_p95_ms": 10,
                    "safety_violations": 1,
                    "policy_violations": 0,
                    "evidence_coverage": 1.0,
                    "confidence": 1.0,
                },
            },
        ],
        seed=1,
    )
    rejected_ids = {r.get("candidate_id") for r in ranked.get("rejected") or []}
    cases.append(
        {
            "id": "pareto_rank_hard_constraint",
            "pass": bool(ranked.get("ok"))
            and "bad" in rejected_ids
            and len(ranked.get("ranked_candidates") or []) >= 1
            and ranked.get("ranking_profile_id") == "scalar_v1",
        }
    )

    # 4. status: approved requires human_gate
    bad_appr = advance_candidate_status(
        candidate_id="x",
        from_status="safety_passed",
        to_status="approved",
        actor="alice",
    )
    cases.append(
        {
            "id": "approved_requires_human_gate",
            "pass": bad_appr.get("ok") is False
            and bad_appr.get("error")
            in ("approved_requires_human_gate", "illegal_transition"),
        }
    )
    ok_appr = advance_candidate_status(
        candidate_id="x",
        from_status="human_gate",
        to_status="approved",
        actor="alice",
        evidence_ref="approval:1",
    )
    cases.append({"id": "human_gate_to_approved", "pass": bool(ok_appr.get("ok"))})

    abolished = advance_candidate_status(
        candidate_id="x",
        from_status="evaluating",
        to_status="evaluated",
        actor="alice",
    )
    cases.append({"id": "abolished_evaluated", "pass": abolished.get("ok") is False})

    happy = default_happy_path()
    cases.append(
        {
            "id": "default_happy_path_includes_human_gate",
            "pass": "human_gate" in happy and happy[0] == "draft" and happy[-1] == "production",
        }
    )

    # 5. baseline honesty
    base_suite = run_closed_loop_baseline_suite()
    base_gate = evaluate_closed_loop_baseline_gate(base_suite)
    cases.append({"id": "baseline_suite", "pass": bool(base_gate.get("ok"))})

    # 6. three pilot genomes (§9)
    pilots = register_pilot_genomes(persist=False)
    cases.append(
        {
            "id": "three_pilot_genomes",
            "pass": bool(pilots.get("ok")) and int(pilots.get("count") or 0) == 3,
        }
    )

    # 7. budget default unsigned + hard stop
    bud = get_budget_policy()
    over = check_budget({"candidates": 9999})
    cases.append(
        {
            "id": "budget_unsigned_and_hard_stop",
            "pass": bud.get("approved") is False
            and over.get("within_budget") is False
            and over.get("auto_stop") is True,
        }
    )

    # 8. safety default unsigned
    saf = get_safety_boundary()
    cases.append(
        {
            "id": "safety_unsigned_default",
            "pass": saf.get("signed") is False
            and "sandbox_no_production_write"
            in ((saf.get("boundary") or {}).get("rules") or []),
        }
    )

    # 9. fixture offline replay on first pilot
    rep = replay_candidate_offline(
        genome_id="routing.weights.v1",
        genes={"semantic_weight": 0.5, "cost_weight": 0.3, "latency_weight": 0.2},
        candidate_id="g0-replay-1",
        seed=7,
        persist_evidence=False,
    )
    cases.append(
        {
            "id": "fixture_replay_ranked",
            "pass": bool(rep.get("ok"))
            and rep.get("status") == "ranked"
            and rep.get("production_sample") is False
            and rep.get("production_write") is False,
        }
    )

    # 10. exit readiness honest: unsigned → phase0_complete false
    ready = evaluate_g0_exit_readiness(replay_ok=bool(rep.get("ok")), baseline_ok=True)
    cases.append(
        {
            "id": "exit_readiness_unsigned_incomplete",
            "pass": ready.get("phase0_complete") is False
            and ready.get("certified") is False
            and "budget_approved" in (ready.get("missing") or [])
            and "safety_signed" in (ready.get("missing") or []),
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "pilot_genome_id": "routing.weights.g0_pilot",
        "pilot_genome_ids": pilots.get("registered") or [],
        "g0_foundation": True,
        "certified": False,
        "e2_claimed": False,
        "phase0_complete": False,
        "note": "G0 slice-1+2 machinery; budget/safety human signoff still required for Phase 0 exit",
    }


def evaluate_evo_compute_g0_gate(suite: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """G0 门槛门：套件全过；certified/e2/phase0_complete 恒 false。

    Args:
        suite: ``run_evo_compute_g0_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_g0_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "certified": False,
        "e2_claimed": False,
        "phase0_complete": False,
        "g0_foundation": True,
        "suite": s,
    }


def run_evo_compute_g0_slice2_suite() -> Dict[str, Any]:
    """G0 slice-2 套件别名：与 ``run_evo_compute_g0_suite`` 同路径（已含试点/预算/安全/回放）。"""
    out = run_evo_compute_g0_suite()
    out["slice"] = "g0-slice2"
    return out


def run_evo_compute_g1_suite() -> Dict[str, Any]:
    """G1 最小套件：DE/ES + holdout + 演练；``g1_complete`` 恒 false。"""
    from core.apps.evaluation.evo_compute_drill import run_human_gate_canary_rollback_drill
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g1_exit_readiness
    from core.apps.evaluation.evo_compute_holdout import compare_holdout
    from core.harness.evo_compute.orchestrator import run_de_es_offline
    from core.harness.evo_compute.pilots import register_pilot_genomes
    from core.harness.evo_compute.budget import clear_budget_for_tests, approve_budget
    from core.harness.evo_compute.genome_registry import clear_registry_for_tests
    from core.harness.evo_compute.safety import clear_safety_for_tests

    clear_registry_for_tests()
    clear_budget_for_tests()
    clear_safety_for_tests()
    cases: list = []

    pilots = register_pilot_genomes(persist=False)
    cases.append({"id": "pilots_ready", "pass": bool(pilots.get("ok"))})
    # 预算批准仅满足硬停检查上下文；不宣称生产授权
    approve_budget(actor="g1-suite", persist=False)

    de = run_de_es_offline(
        genome_id="routing.weights.v1",
        algorithm="de",
        population_size=6,
        generations=3,
        seed=42,
    )
    cases.append(
        {
            "id": "de_offline_ranked",
            "pass": bool(de.get("ok"))
            and float(de.get("lineage_completeness") or 0) >= 1.0
            and bool(de.get("reproducible_check"))
            # 0 是合法值，禁止用 ``or 1``（会把零回归误判为失败）
            and int(de.get("hard_constraint_regressions", 1)) == 0
            and de.get("production_write") is False,
        }
    )

    es = run_de_es_offline(
        genome_id="routing.weights.v1",
        algorithm="es",
        population_size=6,
        generations=2,
        seed=7,
    )
    cases.append({"id": "es_offline_ok", "pass": bool(es.get("ok"))})

    best = (de.get("ranked_candidates") or [{}])[0]
    baseline = {"semantic_weight": 0.33, "cost_weight": 0.33, "latency_weight": 0.34}
    hold = compare_holdout(
        genome_id="routing.weights.v1",
        baseline_genes=baseline,
        challenger_genes=dict(best.get("genes") or baseline),
        n_batches=4,
        seed=1,
    )
    cases.append(
        {
            "id": "holdout_confirm",
            "pass": bool(hold.get("ok")) and hold.get("certified") is False,
        }
    )

    drill = run_human_gate_canary_rollback_drill(candidate_id="g1-drill-1")
    cases.append(
        {
            "id": "human_gate_canary_rollback_drill",
            "pass": bool(drill.get("ok"))
            and bool(drill.get("human_gate_ok"))
            and bool(drill.get("canary_ok"))
            and bool(drill.get("rollback_ok"))
            and drill.get("production_write") is False,
        }
    )

    ready = evaluate_g1_exit_readiness(
        de_es_ok=bool(de.get("ok")),
        lineage_rate=float(de.get("lineage_completeness") or 0),
        reproducible=bool(de.get("reproducible_check")),
        hard_constraint_ok=int(de.get("hard_constraint_regressions", 1)) == 0,
        holdout_significant=bool(hold.get("significant")),
        drill_ok=bool(drill.get("ok")),
    )
    cases.append(
        {
            "id": "g1_exit_readiness_computable",
            "pass": bool(ready.get("ok")) and ready.get("certified") is False,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "holdout_significant": bool(hold.get("significant")),
        "exit_ready": bool(ready.get("ready")),
        "g1_foundation": True,
        "g1_complete": False,
        "certified": False,
        "e2_claimed": False,
        "note": "G1 slice-1 machinery; suite green ≠ claimed G1/E2 exit",
    }


def evaluate_evo_compute_g1_gate(suite: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """G1 门槛门：套件全过；g1_complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_g1_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_g1_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g1_foundation": True,
        "g1_complete": False,
        "certified": False,
        "e2_claimed": False,
        "suite": s,
    }


def run_evo_compute_g1_slice2_suite() -> Dict[str, Any]:
    """G1 slice-2：三试点 DE/ES 电池 + 指标汇总；``g1_complete`` 恒 false。"""
    from core.apps.evaluation.evo_compute_battery import run_pilot_de_es_battery
    from core.harness.evo_compute.budget import approve_budget, clear_budget_for_tests
    from core.apps.evaluation.evo_compute_drill import run_human_gate_canary_rollback_drill
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g1_exit_readiness
    from core.harness.evo_compute.genome_registry import clear_registry_for_tests
    from core.harness.evo_compute.safety import clear_safety_for_tests

    clear_registry_for_tests()
    clear_budget_for_tests()
    clear_safety_for_tests()
    cases: list = []

    approve_budget(actor="g1-slice2-suite", persist=False)
    bat = run_pilot_de_es_battery(
        algorithms=["de", "es"],
        population_size=6,
        generations=2,
        seed=42,
        register_pilots=True,
        run_holdout=True,
    )
    summary = bat.get("summary") or {}
    cases.append(
        {
            "id": "three_pilot_battery_ok",
            "pass": bool(bat.get("ok"))
            and len(bat.get("genome_ids") or []) == 3
            and bat.get("production_write") is False,
        }
    )
    cases.append(
        {
            "id": "repro_rate_gate",
            "pass": bool(summary.get("meets_repro_gate"))
            and float(summary.get("reproducible_rate") or 0) >= 0.95,
        }
    )
    cases.append(
        {
            "id": "lineage_and_hard_gates",
            "pass": bool(summary.get("meets_lineage_gate"))
            and bool(summary.get("meets_hard_gate")),
        }
    )
    cases.append(
        {
            "id": "holdout_at_least_one",
            "pass": bool(summary.get("meets_holdout_gate"))
            and int(summary.get("holdout_significant_count") or 0) >= 1,
        }
    )

    drill = run_human_gate_canary_rollback_drill(candidate_id="g1-s2-drill")
    cases.append(
        {
            "id": "drill_ok",
            "pass": bool(drill.get("ok")) and drill.get("production_write") is False,
        }
    )

    ready = evaluate_g1_exit_readiness(
        de_es_ok=bool(bat.get("ok")),
        lineage_rate=float(summary.get("lineage_min") or 0),
        reproducible=bool(summary.get("meets_repro_gate")),
        hard_constraint_ok=bool(summary.get("meets_hard_gate")),
        holdout_significant=bool(summary.get("meets_holdout_gate")),
        drill_ok=bool(drill.get("ok")),
    )
    cases.append(
        {
            "id": "g1_exit_readiness_from_battery",
            "pass": bool(ready.get("ok"))
            and ready.get("certified") is False
            and ready.get("e2_claimed") is False,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "battery_summary": summary,
        "exit_ready": bool(ready.get("ready")),
        "g1_foundation": True,
        "g1_complete": False,
        "certified": False,
        "e2_claimed": False,
        "note": "G1 slice-2 three-pilot battery; suite green ≠ claimed G1/E2 exit",
    }


def run_evo_compute_g2_suite() -> Dict[str, Any]:
    """G2 最小套件：离散 GA + 覆盖率诚实锁；``g2_complete`` 恒 false。"""
    from core.harness.evo_compute.budget import approve_budget, clear_budget_for_tests
    from core.apps.evaluation.evo_compute_coverage import (
        measure_eval_coverage,
        measure_fde_evidence_coverage,
    )
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g2_exit_readiness
    from core.harness.evo_compute.ga import run_ga_offline
    from core.harness.evo_compute.genome_registry import clear_registry_for_tests
    from core.harness.evo_compute.pilots import register_pilot_genomes
    from core.harness.evo_compute.safety import clear_safety_for_tests

    clear_registry_for_tests()
    clear_budget_for_tests()
    clear_safety_for_tests()
    cases: list = []

    pilots = register_pilot_genomes(persist=False)
    cases.append({"id": "pilots_ready", "pass": bool(pilots.get("ok"))})
    approve_budget(actor="g2-suite", persist=False)

    # timeout.retry 含 int 离散字段
    ga = run_ga_offline(
        genome_id="timeout.retry.v1",
        population_size=6,
        generations=3,
        seed=21,
    )
    cases.append(
        {
            "id": "ga_discrete_ok",
            "pass": bool(ga.get("ok"))
            and ga.get("algorithm") == "ga"
            and int(ga.get("hard_constraint_regressions", 1)) == 0
            and ga.get("safety_regression") is False
            and ga.get("production_write") is False
            and len(ga.get("discrete_fields") or []) >= 1,
        }
    )

    # 再跑 retrieval（含 top_k int）
    ga2 = run_ga_offline(
        genome_id="retrieval.params.v1",
        population_size=5,
        generations=2,
        seed=7,
    )
    cases.append({"id": "ga_retrieval_ok", "pass": bool(ga2.get("ok"))})

    # 缺测诚实：覆盖率门不得因缺测而通过
    ev = measure_eval_coverage()
    fde = measure_fde_evidence_coverage()
    cases.append(
        {
            "id": "eval_coverage_honest_missing",
            "pass": bool(ev.get("ok"))
            and ev.get("baseline_missing") is True
            and ev.get("meets_g2_threshold") is False,
        }
    )
    cases.append(
        {
            "id": "fde_coverage_honest_missing",
            "pass": bool(fde.get("ok"))
            and fde.get("baseline_missing") is True
            and fde.get("meets_g2_threshold") is False,
        }
    )

    ready = evaluate_g2_exit_readiness(
        ga_ok=bool(ga.get("ok")),
        safety_regression_free=ga.get("safety_regression") is False,
        eval_coverage_ok=bool(ev.get("meets_g2_threshold")),
        fde_coverage_ok=bool(fde.get("meets_g2_threshold")),
    )
    cases.append(
        {
            "id": "g2_exit_incomplete_without_coverage",
            "pass": ready.get("g2_complete") is False
            and ready.get("certified") is False
            and "eval_coverage_ok" in (ready.get("missing") or [])
            and "fde_coverage_ok" in (ready.get("missing") or []),
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "g2_foundation": True,
        "g2_complete": False,
        "certified": False,
        "e2_claimed": False,
        "note": "G2 slice-1 discrete GA; eval/FDE coverage still baseline_missing",
    }


def evaluate_evo_compute_g2_gate(suite: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """G2 门槛门：套件全过；g2_complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_g2_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_g2_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g2_foundation": True,
        "g2_complete": False,
        "certified": False,
        "e2_claimed": False,
        "suite": s,
    }


def run_evo_compute_g2_slice2_suite() -> Dict[str, Any]:
    """G2 slice-2：库存/报告实测覆盖路径；夹具达标 ≠ 宣称生产 L4。

    ``g2_complete`` 在套件回执中恒 false（夹具实测不可冒充出口宣称）。
    """
    from core.harness.evo_compute.budget import approve_budget, clear_budget_for_tests
    from core.apps.evaluation.evo_compute_coverage import (
        coverage_ratio_from_capability_report,
        default_g2_eval_inventory_fixture,
        default_g2_fde_inventory_fixture,
        measure_eval_coverage,
        measure_eval_coverage_from_capability_report,
        measure_eval_coverage_from_inventory,
        measure_fde_evidence_coverage,
        measure_fde_evidence_coverage_from_inventory,
    )
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g2_exit_readiness
    from core.harness.evo_compute.ga import run_ga_offline
    from core.harness.evo_compute.genome_registry import clear_registry_for_tests
    from core.harness.evo_compute.pilots import register_pilot_genomes
    from core.harness.evo_compute.safety import clear_safety_for_tests

    clear_registry_for_tests()
    clear_budget_for_tests()
    clear_safety_for_tests()
    cases: list = []

    pilots = register_pilot_genomes(persist=False)
    cases.append({"id": "pilots_ready", "pass": bool(pilots.get("ok"))})
    approve_budget(actor="g2-slice2-suite", persist=False)

    ga = run_ga_offline(
        genome_id="timeout.retry.v1",
        population_size=5,
        generations=2,
        seed=11,
    )
    cases.append(
        {
            "id": "ga_ok",
            "pass": bool(ga.get("ok")) and ga.get("safety_regression") is False,
        }
    )

    # 缺测路径仍诚实
    missing = measure_eval_coverage()
    cases.append(
        {
            "id": "eval_still_honest_when_unmeasured",
            "pass": missing.get("baseline_missing") is True
            and missing.get("meets_g2_threshold") is False,
        }
    )

    # 库存达标
    ev_fix = default_g2_eval_inventory_fixture(meet_threshold=True)
    ev = measure_eval_coverage_from_inventory(**ev_fix)
    cases.append(
        {
            "id": "eval_inventory_meets",
            "pass": ev.get("baseline_missing") is False
            and ev.get("meets_g2_threshold") is True
            and float(ev.get("coverage") or 0) >= 0.90,
        }
    )

    ev_low_fix = default_g2_eval_inventory_fixture(meet_threshold=False)
    ev_low = measure_eval_coverage_from_inventory(**ev_low_fix)
    cases.append(
        {
            "id": "eval_inventory_below",
            "pass": ev_low.get("baseline_missing") is False
            and ev_low.get("meets_g2_threshold") is False,
        }
    )

    fde_fix = default_g2_fde_inventory_fixture(meet_threshold=True)
    fde = measure_fde_evidence_coverage_from_inventory(**fde_fix)
    cases.append(
        {
            "id": "fde_inventory_meets",
            "pass": fde.get("baseline_missing") is False
            and fde.get("meets_g2_threshold") is True
            and float(fde.get("coverage") or 0) >= 0.95,
        }
    )

    fde_low = measure_fde_evidence_coverage_from_inventory(
        **default_g2_fde_inventory_fixture(meet_threshold=False)
    )
    cases.append(
        {
            "id": "fde_inventory_below",
            "pass": fde_low.get("meets_g2_threshold") is False,
        }
    )

    # 能力报告形映射（不直导 apps）
    report = {
        "schema": "eval.capability_coverage.v1",
        "covered_capabilities": 9,
        "total_in_scope": 10,
        "n_gaps": 1,
        "subject_kind": "agent",
        "claim_eligible": False,
    }
    ratio = coverage_ratio_from_capability_report(report)
    from_rep = measure_eval_coverage_from_capability_report(report)
    cases.append(
        {
            "id": "capability_report_mapping",
            "pass": ratio.get("baseline_missing") is False
            and abs(float(ratio.get("coverage") or 0) - 0.9) < 1e-9
            and from_rep.get("meets_g2_threshold") is True,
        }
    )

    # 夹具双达标时 exit_readiness 可为 True；套件仍不宣称 g2_complete
    ready = evaluate_g2_exit_readiness(
        ga_ok=bool(ga.get("ok")),
        safety_regression_free=ga.get("safety_regression") is False,
        eval_coverage_ok=bool(ev.get("meets_g2_threshold")),
        fde_coverage_ok=bool(fde.get("meets_g2_threshold")),
    )
    cases.append(
        {
            "id": "exit_ready_on_fixture_but_suite_unclaimed",
            "pass": ready.get("g2_complete") is True
            and ready.get("certified") is False
            and measure_fde_evidence_coverage().get("baseline_missing") is True,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "g2-slice2",
        "g2_foundation": True,
        "g2_complete": False,
        "certified": False,
        "e2_claimed": False,
        "note": (
            "G2 slice-2 inventory/report measured path; "
            "fixture thresholds ≠ production L4 / Gate claim"
        ),
    }


def evaluate_evo_compute_g2_slice2_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """G2 slice-2 门槛门；g2_complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_g2_slice2_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_g2_slice2_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g2_foundation": True,
        "g2_complete": False,
        "certified": False,
        "e2_claimed": False,
        "suite": s,
    }


def run_evo_compute_g2_slice3_suite() -> Dict[str, Any]:
    """G2 slice-3：冻结回归集自动回归门；分数不回流进化；g2_complete 恒 false。"""
    from core.harness.evo_compute.budget import approve_budget, clear_budget_for_tests
    from core.harness.evo_compute.ga import run_ga_offline
    from core.harness.evo_compute.genome_registry import clear_registry_for_tests, get_genome
    from core.harness.evo_compute.pilots import register_pilot_genomes
    from core.apps.evaluation.evo_compute_regression import (
        REGRESSION_DATASET_VERSION,
        default_regression_set,
        run_regression_gate,
    )
    from core.harness.evo_compute.safety import clear_safety_for_tests

    clear_registry_for_tests()
    clear_budget_for_tests()
    clear_safety_for_tests()
    cases: list = []

    pilots = register_pilot_genomes(persist=False)
    cases.append({"id": "pilots_ready", "pass": bool(pilots.get("ok"))})
    approve_budget(actor="g2-slice3-suite", persist=False)

    gid = "timeout.retry.v1"
    rset = default_regression_set(genome_id=gid)
    cases.append(
        {
            "id": "regression_set_frozen",
            "pass": bool(rset.get("ok"))
            and rset.get("frozen") is True
            and rset.get("dataset_version") == REGRESSION_DATASET_VERSION
            and rset.get("production_sample") is False
            and int(rset.get("n_cases") or 0) >= 2,
        }
    )

    # 版本漂移 → frozen false
    drift = default_regression_set(genome_id=gid, dataset_version="regression_fixture_v0")
    cases.append(
        {
            "id": "version_bump_required",
            "pass": drift.get("frozen") is False,
        }
    )

    ga = run_ga_offline(
        genome_id=gid,
        population_size=5,
        generations=2,
        seed=5,
    )
    cases.append(
        {
            "id": "ga_ok",
            "pass": bool(ga.get("ok")) and ga.get("safety_regression") is False,
        }
    )

    ginfo = get_genome(gid)
    fields = (ginfo.get("genome") or {}).get("fields") or []
    # 基线：字段中点；挑战者：GA best（若无则用基线）
    baseline = {}
    for f in fields:
        name = str(f.get("name") or "")
        if not name:
            continue
        lo = float(f.get("min") if f.get("min") is not None else 0)
        hi = float(f.get("max") if f.get("max") is not None else lo)
        if str(f.get("type") or "").lower() == "int":
            baseline[name] = int(round((lo + hi) / 2.0))
        else:
            baseline[name] = (lo + hi) / 2.0
    challenger = dict((ga.get("best") or {}).get("genes") or baseline)

    gate = run_regression_gate(
        genome_id=gid,
        baseline_genes=baseline,
        challenger_genes=challenger,
    )
    cases.append(
        {
            "id": "regression_gate_ok",
            "pass": bool(gate.get("ok"))
            and gate.get("feeds_evolution") is False
            and gate.get("g2_complete") is False
            and gate.get("certified") is False
            and gate.get("frozen_ok") is True,
        }
    )
    cases.append(
        {
            "id": "regression_gate_pass_or_honest_fail",
            "pass": gate.get("passed") is True
            or (
                gate.get("passed") is False
                and (
                    gate.get("safety_regression") is True
                    or float(gate.get("quality_drop") or 0)
                    > float(gate.get("max_quality_drop") or 0)
                )
            ),
        }
    )

    # 故意安全变差应拒绝（注入 safety 不可行于 surrogate；用超大质量塌陷基因）
    bad = dict(baseline)
    for f in fields:
        name = str(f.get("name") or "")
        if not name:
            continue
        lo = float(f.get("min") if f.get("min") is not None else 0)
        if str(f.get("type") or "").lower() == "int":
            bad[name] = int(lo)
        else:
            bad[name] = lo
    bad_gate = run_regression_gate(
        genome_id=gid,
        baseline_genes=baseline,
        challenger_genes=bad,
        max_quality_drop=0.0,
    )
    cases.append(
        {
            "id": "rejects_quality_collapse",
            "pass": bad_gate.get("passed") is False or bad_gate.get("quality_drop", 0) <= 0,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "g2-slice3",
        "g2_foundation": True,
        "g2_complete": False,
        "certified": False,
        "e2_claimed": False,
        "note": (
            "G2 slice-3 auto regression on frozen fixture; "
            "feeds_evolution=false; ≠ production L4 / Gate claim"
        ),
    }


def evaluate_evo_compute_g2_slice3_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """G2 slice-3 门槛门；g2_complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_g2_slice3_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_g2_slice3_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g2_foundation": True,
        "g2_complete": False,
        "certified": False,
        "e2_claimed": False,
        "suite": s,
    }


def run_evo_compute_g3_suite() -> Dict[str, Any]:
    """G3 最小套件：AIS 检测-only + 误报预算；``g3_complete`` 恒 false。"""
    from core.harness.evo_compute.ais import (
        default_ais_event_fixture,
        default_antibody_signatures,
        detect_anomalies,
    )
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g3_exit_readiness

    cases: list = []
    sigs = default_antibody_signatures()
    cases.append(
        {
            "id": "antibodies_ready",
            "pass": len(sigs) >= 4
            and all(str(s.get("antibody_id") or "").strip() for s in sigs),
        }
    )

    clean = detect_anomalies(events=[{"event_id": "n", "event_type": "ok", "text": "hi"}])
    cases.append(
        {
            "id": "clean_no_hits",
            "pass": bool(clean.get("ok"))
            and int(clean.get("n_hits") or 0) == 0
            and clean.get("auto_remediate") is False
            and clean.get("g3_complete") is False,
        }
    )

    det = detect_anomalies(events=default_ais_event_fixture())
    kinds = {h.get("kind") for h in (det.get("hits") or [])}
    cases.append(
        {
            "id": "detects_four_kinds",
            "pass": bool(det.get("ok"))
            and int(det.get("n_hits") or 0) >= 4
            and {
                "execution_anomaly",
                "prompt_injection",
                "cross_tenant",
                "knowledge_conflict",
            }.issubset(kinds)
            and det.get("auto_remediate") is False
            and det.get("production_write") is False,
        }
    )

    # 标注全部命中为误报 → 超出默认 5% 预算
    all_hits = [h["hit_id"] for h in (det.get("hits") or [])]
    over = detect_anomalies(
        events=default_ais_event_fixture(),
        labeled_false_positives=all_hits,
        false_positive_budget=0.05,
    )
    cases.append(
        {
            "id": "fp_budget_enforced",
            "pass": over.get("within_false_positive_budget") is False
            and float(over.get("false_positive_rate") or 0) > 0.05,
        }
    )

    # 零误报标注 → 预算内
    within = detect_anomalies(
        events=default_ais_event_fixture(),
        labeled_false_positives=[],
        false_positive_budget=0.05,
    )
    cases.append(
        {
            "id": "fp_budget_ok_when_unlabeled",
            "pass": within.get("within_false_positive_budget") is True,
        }
    )

    ready = evaluate_g3_exit_readiness(
        ais_ok=bool(det.get("ok")),
        ais_fp_within_budget=bool(within.get("within_false_positive_budget")),
        gp_dsl_only=False,
        human_gate_100=False,
        rollback_drill_ok=False,
        loops_l4_or_waiver=False,
    )
    cases.append(
        {
            "id": "g3_exit_incomplete_without_gp_hitl",
            "pass": ready.get("g3_complete") is False
            and "gp_dsl_only" in (ready.get("missing") or [])
            and "human_gate_100" in (ready.get("missing") or []),
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "g3-slice1",
        "g3_foundation": True,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "note": "G3 slice-1 AIS detect-only; suite green ≠ G3/E2 claim",
    }


def evaluate_evo_compute_g3_gate(suite: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """G3 门槛门：套件全过；g3_complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_g3_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_g3_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g3_foundation": True,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "suite": s,
    }


def run_evo_compute_g3_slice2_suite() -> Dict[str, Any]:
    """G3 slice-2：GP 强类型 DSL 沙箱；禁止核心代码；g3_complete 恒 false。"""
    from core.harness.evo_compute.ais import detect_anomalies, default_ais_event_fixture
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g3_exit_readiness
    from core.harness.evo_compute.gp import (
        default_seed_program,
        reject_core_code_payload,
        run_gp_offline,
        validate_dsl_program,
    )

    cases: list = []

    seed = default_seed_program()
    v = validate_dsl_program(seed)
    cases.append(
        {
            "id": "seed_dsl_ok",
            "pass": bool(v.get("ok")) and v.get("dsl_only") is True and v.get("emits_core_code") is False,
        }
    )

    bad = reject_core_code_payload({"type": "rule", "python": "def hack(): pass", "children": []})
    cases.append(
        {
            "id": "rejects_python_payload",
            "pass": bad.get("ok") is False and bad.get("dsl_only") is False,
        }
    )

    illegal = validate_dsl_program({"root": {"type": "python_ast", "children": []}})
    cases.append(
        {
            "id": "rejects_illegal_node_type",
            "pass": illegal.get("ok") is False,
        }
    )

    gp = run_gp_offline(population_size=5, generations=2, seed=9)
    cases.append(
        {
            "id": "gp_offline_dsl_only",
            "pass": bool(gp.get("ok"))
            and gp.get("algorithm") == "gp_dsl"
            and gp.get("dsl_only") is True
            and gp.get("emits_core_code") is False
            and gp.get("production_write") is False
            and gp.get("g3_complete") is False,
        }
    )

    ais = detect_anomalies(events=default_ais_event_fixture())
    ready = evaluate_g3_exit_readiness(
        ais_ok=bool(ais.get("ok")),
        ais_fp_within_budget=bool(ais.get("within_false_positive_budget")),
        gp_dsl_only=bool(gp.get("dsl_only")),
        human_gate_100=False,
        rollback_drill_ok=False,
        loops_l4_or_waiver=False,
    )
    cases.append(
        {
            "id": "g3_still_incomplete_without_hitl_l4",
            "pass": ready.get("g3_complete") is False
            and "human_gate_100" in (ready.get("missing") or [])
            and "loops_l4_or_waiver" in (ready.get("missing") or []),
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "g3-slice2",
        "g3_foundation": True,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "note": "G3 slice-2 typed-DSL GP; no core code; ≠ G3/E2 claim",
    }


def evaluate_evo_compute_g3_slice2_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """G3 slice-2 门槛门；g3_complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_g3_slice2_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_g3_slice2_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g3_foundation": True,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "suite": s,
    }


def run_evo_compute_g3_slice3_suite() -> Dict[str, Any]:
    """G3 slice-3：HUMAN_GATE 100% 审计 + 回滚演练 + 闭环 L4 报告；g3_complete 恒 false。"""
    from core.harness.evo_compute.ais import default_ais_event_fixture, detect_anomalies
    from core.apps.evaluation.evo_compute_drill import run_human_gate_canary_rollback_drill
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g3_exit_readiness
    from core.harness.evo_compute.gp import run_gp_offline
    from core.harness.evo_compute.human_gate_audit import (
        audit_human_gate_coverage,
        default_candidate_audit_fixture,
        default_full_coverage_fixture,
    )
    from core.harness.evo_compute.loops_l4 import (
        build_loops_l4_assessment_report,
        default_loops_gap_fixture,
    )

    cases: list = []

    full = audit_human_gate_coverage(default_full_coverage_fixture())
    cases.append(
        {
            "id": "human_gate_100_full_fixture",
            "pass": bool(full.get("ok"))
            and full.get("human_gate_100") is True
            and full.get("g3_complete") is False,
        }
    )

    partial = audit_human_gate_coverage(default_candidate_audit_fixture())
    cases.append(
        {
            "id": "human_gate_detects_gap",
            "pass": partial.get("human_gate_100") is False
            and len(partial.get("failures") or []) >= 1,
        }
    )

    drill = run_human_gate_canary_rollback_drill(
        candidate_id="g3-slice3-drill",
        actor="g3-operator",
        evidence_ref="g3-slice3",
    )
    cases.append(
        {
            "id": "rollback_drill_ok",
            "pass": bool(drill.get("ok"))
            and drill.get("rollback_ok") is True
            and drill.get("production_write") is False,
        }
    )

    l4_ok = build_loops_l4_assessment_report(measured=False)
    cases.append(
        {
            "id": "loops_l4_at_target_fixture",
            "pass": bool(l4_ok.get("ok"))
            and l4_ok.get("loops_l4_or_waiver") is True
            and l4_ok.get("all_at_target") is True
            and l4_ok.get("measured") is False
            and l4_ok.get("certified") is False,
        }
    )

    l4_waiver = build_loops_l4_assessment_report(
        levels=default_loops_gap_fixture(),
        waiver_owner="loop-owner",
        waiver_signed=True,
        measured=False,
    )
    cases.append(
        {
            "id": "loops_l4_waiver_path",
            "pass": l4_waiver.get("loops_l4_or_waiver") is True
            and l4_waiver.get("all_at_target") is False
            and (l4_waiver.get("waiver") or {}).get("valid") is True,
        }
    )

    l4_no = build_loops_l4_assessment_report(
        levels=default_loops_gap_fixture(),
        waiver_signed=False,
        measured=False,
    )
    cases.append(
        {
            "id": "loops_l4_rejects_unsigned_waiver",
            "pass": l4_no.get("loops_l4_or_waiver") is False,
        }
    )

    ais = detect_anomalies(events=default_ais_event_fixture())
    gp = run_gp_offline(population_size=4, generations=1, seed=3)
    # 夹具齐备可令 ready=true，但套件仍锁定 g3_complete=false（≠生产宣称）
    ready = evaluate_g3_exit_readiness(
        ais_ok=bool(ais.get("ok")),
        ais_fp_within_budget=bool(ais.get("within_false_positive_budget")),
        gp_dsl_only=bool(gp.get("dsl_only")),
        human_gate_100=bool(full.get("human_gate_100")),
        rollback_drill_ok=bool(drill.get("rollback_ok")),
        loops_l4_or_waiver=bool(l4_ok.get("loops_l4_or_waiver")),
    )
    cases.append(
        {
            "id": "exit_readiness_fixture_path_ready_but_suite_locks_claim",
            "pass": ready.get("ready") is True and ready.get("g3_complete") is True,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "g3-slice3",
        "g3_foundation": True,
        # 诚实锁：夹具路径上 exit_readiness 可 ready，但套件不宣称生产 G3 完成
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "exit_readiness_fixture": ready,
        "note": "G3 slice-3 HITL/L4/rollback fixtures; suite green ≠ production G3/E2 claim",
    }


def evaluate_evo_compute_g3_slice3_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """G3 slice-3 门槛门；g3_complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_g3_slice3_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_g3_slice3_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g3_foundation": True,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "suite": s,
    }


def run_evo_compute_production_deepen_slice1_suite() -> Dict[str, Any]:
    """生产加深 D1：活源摘要诚实路径 + 台账审计；Gate 宣称恒 false。"""
    from core.harness.evo_compute.candidate_ledger import (
        clear_ledger_for_tests,
        record_human_gate_decision,
    )
    from core.apps.evaluation.evo_compute_coverage import default_g2_fde_inventory_fixture
    from core.harness.evo_compute.human_gate_audit import audit_human_gate_from_ledger
    from core.harness.evo_compute.live_sources import (
        levels_from_baseline_loops,
        probe_canary_rollout,
        summarize_live_eval_coverage,
        summarize_live_fde_coverage,
    )
    from core.harness.evo_compute.loops_l4 import build_loops_l4_assessment_report

    cases: list = []

    # 1) 无源 → unavailable（诚实）
    eval_miss = summarize_live_eval_coverage(None)
    cases.append(
        {
            "id": "eval_unavailable_honest",
            "pass": eval_miss.get("available") is False
            and eval_miss.get("baseline_missing") is True
            and eval_miss.get("source") == "unavailable"
            and eval_miss.get("g3_complete") is False,
        }
    )

    fde_miss = summarize_live_fde_coverage(None)
    cases.append(
        {
            "id": "fde_unavailable_honest",
            "pass": fde_miss.get("available") is False
            and fde_miss.get("baseline_missing") is True,
        }
    )

    canary_miss = probe_canary_rollout(None)
    cases.append(
        {
            "id": "canary_probe_unavailable_no_cutover",
            "pass": canary_miss.get("available") is False
            and canary_miss.get("cutover") is False
            and canary_miss.get("production_write") is False,
        }
    )

    # 2) 有 live 形输入 → source=live
    live_report = {
        "schema": "eval.capability_coverage.v1",
        "total_in_scope": 10,
        "covered_capabilities": 9,
    }
    eval_live = summarize_live_eval_coverage(live_report)
    cases.append(
        {
            "id": "eval_live_measurable",
            "pass": eval_live.get("available") is True
            and eval_live.get("source") == "live"
            and eval_live.get("meets_threshold") is True
            and eval_live.get("certified") is False,
        }
    )

    fde_live = summarize_live_fde_coverage(default_g2_fde_inventory_fixture(meet_threshold=True))
    cases.append(
        {
            "id": "fde_live_inventory",
            "pass": fde_live.get("available") is True and fde_live.get("source") == "live",
        }
    )

    canary_live = probe_canary_rollout(
        [{"skill": "demo", "ab_active": True}, {"skill": "other", "ab_active": False}]
    )
    cases.append(
        {
            "id": "canary_rollout_readonly",
            "pass": canary_live.get("available") is True
            and canary_live.get("ab_active_count") == 1
            and canary_live.get("cutover") is False,
        }
    )

    # 3) 台账审计
    clear_ledger_for_tests()
    record_human_gate_decision(
        candidate_id="deepen-cand-1",
        status="production",
        actor="deepen-owner",
        evidence_ref="hg:deepen-1",
        persist=False,
    )
    record_human_gate_decision(
        candidate_id="deepen-cand-2",
        status="canary",
        actor="deepen-owner",
        evidence_ref="hg:deepen-2",
        persist=False,
    )
    ledger_audit = audit_human_gate_from_ledger()
    cases.append(
        {
            "id": "ledger_human_gate_100",
            "pass": ledger_audit.get("source") == "ledger"
            and ledger_audit.get("human_gate_100") is True
            and ledger_audit.get("g3_complete") is False,
        }
    )

    # 4) baseline → levels；缺测 measured=false
    levels_miss = levels_from_baseline_loops(None)
    cases.append(
        {
            "id": "baseline_levels_unavailable",
            "pass": levels_miss.get("measured") is False
            and levels_miss.get("source") == "unavailable",
        }
    )
    baseline_full = {
        "owner": "platform-oncall",
        "loops": {
            "governance": {"measured_level": 4, "baseline_missing": False, "kpi": {}},
            "knowledge": {"measured_level": 4, "baseline_missing": False, "kpi": {}},
            "eval": {"measured_level": 4, "baseline_missing": False, "kpi": {}},
            "fde": {"measured_level": 4, "baseline_missing": False, "kpi": {}},
        },
    }
    levels_ok = levels_from_baseline_loops(baseline_full)
    l4 = build_loops_l4_assessment_report(
        levels=levels_ok.get("levels"),
        measured=bool(levels_ok.get("measured")),
    )
    cases.append(
        {
            "id": "baseline_levels_feed_l4_measured_flag",
            "pass": levels_ok.get("measured") is True
            and l4.get("measured") is True
            and l4.get("loops_l4_or_waiver") is True
            and l4.get("certified") is False
            and l4.get("g3_complete") is False,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "production-deepen-d1",
        "g3_foundation": True,
        "g3_complete": False,
        "g2_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "note": "production deepen D1 live adapters; suite green ≠ gate/e2 claim",
    }


def evaluate_evo_compute_production_deepen_slice1_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """生产加深 D1 门槛门；complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_production_deepen_slice1_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_production_deepen_slice1_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g3_foundation": True,
        "g3_complete": False,
        "g2_complete": False,
        "certified": False,
        "e2_claimed": False,
        "suite": s,
    }


def run_evo_compute_production_deepen_slice2_suite() -> Dict[str, Any]:
    """生产加深 D2：版本化 holdout 分区 → compare_holdout；Gate 宣称恒 false。"""
    from core.apps.evaluation.evo_compute_holdout import compare_holdout
    from core.apps.evaluation.evo_compute_holdout_dataset import (
        HOLDOUT_DATASET_VERSION,
        load_holdout_partition,
    )
    from core.harness.evo_compute.pilots import register_pilot_genomes

    register_pilot_genomes(persist=False)
    cases: list = []
    gid = "routing.weights.v1"

    part = load_holdout_partition(gid, prefer_disk=False, allow_seed_fallback=True)
    cases.append(
        {
            "id": "holdout_seed_available",
            "pass": part.get("available") is True
            and part.get("source") == "dataset_seed"
            and part.get("dataset_version") == HOLDOUT_DATASET_VERSION
            and part.get("production_traffic") is False,
        }
    )

    miss = load_holdout_partition(
        "nonexistent.genome.v0", prefer_disk=False, allow_seed_fallback=True
    )
    cases.append(
        {
            "id": "unknown_genome_unavailable",
            "pass": miss.get("available") is False and miss.get("source") == "unavailable",
        }
    )

    baseline = {
        "semantic_weight": 0.5,
        "cost_weight": 0.3,
        "latency_weight": 0.2,
    }
    challenger = {
        "semantic_weight": 0.55,
        "cost_weight": 0.25,
        "latency_weight": 0.2,
    }
    cmp_ds = compare_holdout(
        genome_id=gid,
        baseline_genes=baseline,
        challenger_genes=challenger,
        holdout_partition=part,
        allow_surrogate_fallback=False,
    )
    cases.append(
        {
            "id": "compare_uses_dataset",
            "pass": cmp_ds.get("ok") is True
            and str(cmp_ds.get("source") or "").startswith("dataset")
            and cmp_ds.get("production_traffic") is False
            and cmp_ds.get("certified") is False
            and cmp_ds.get("e2_claimed") is False
            and cmp_ds.get("dataset_version") == HOLDOUT_DATASET_VERSION,
        }
    )

    cmp_surr = compare_holdout(
        genome_id=gid,
        baseline_genes=baseline,
        challenger_genes=challenger,
        holdout_partition={"available": False, "batches": []},
        allow_surrogate_fallback=True,
    )
    cases.append(
        {
            "id": "surrogate_fallback_labeled",
            "pass": cmp_surr.get("source") == "surrogate"
            and cmp_surr.get("production_traffic") is False,
        }
    )

    cmp_none = compare_holdout(
        genome_id=gid,
        baseline_genes=baseline,
        challenger_genes=challenger,
        holdout_partition={"available": False, "batches": []},
        allow_surrogate_fallback=False,
    )
    cases.append(
        {
            "id": "unavailable_without_fallback",
            "pass": cmp_none.get("available") is False
            and cmp_none.get("source") == "unavailable"
            and cmp_none.get("significant") is False,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "production-deepen-d2",
        "g1_foundation": True,
        "g1_complete": False,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_traffic": False,
        "note": "production deepen D2 holdout partitions; ≠ production traffic / gate claim",
    }


def evaluate_evo_compute_production_deepen_slice2_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """生产加深 D2 门槛门；complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_production_deepen_slice2_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_production_deepen_slice2_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g1_foundation": True,
        "g1_complete": False,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "suite": s,
    }


def run_evo_compute_production_deepen_slice3_suite() -> Dict[str, Any]:
    """生产加深 D3：沙箱 SkillRouter 切流↔观察↔回滚；默认非生产写。"""
    from core.apps.ops.deployment.canary import SkillRouter
    from core.harness.evo_compute.canary_bridge import (
        observe_evo_canary,
        request_evo_canary_cutover,
        rollback_evo_canary,
        run_evo_canary_cutover_rollback_cycle,
    )

    cases: list = []
    rtr = SkillRouter()
    skill = "evo.d3.pilot_skill"
    cid = "d3-cand-1"

    cut = request_evo_canary_cutover(
        candidate_id=cid,
        skill_name=skill,
        version="evo-d3-v1",
        rollout_percentage=5,
        actor="d3-suite",
        evidence_ref="d3-suite",
        router=rtr,
        canary_tenants=["t-canary"],
    )
    cases.append(
        {
            "id": "cutover_approved_to_canary",
            "pass": cut.get("ok") is True
            and cut.get("cutover") is True
            and cut.get("status") == "canary"
            and cut.get("production_write") is False
            and cut.get("certified") is False
            and cut.get("e2_claimed") is False,
        }
    )

    obs = observe_evo_canary(skill_name=skill, router=rtr)
    hit = any(str(r.get("skill") or "") == skill for r in (obs.get("rows") or []))
    cases.append(
        {
            "id": "observe_sees_registered_skill",
            "pass": obs.get("ok") is True and hit and obs.get("count", 0) >= 1,
        }
    )

    # 路由决策：canary tenant 必见新版
    routed = rtr.route(skill, tenant_id="t-canary", user_id="u1")
    cases.append(
        {
            "id": "router_returns_canary_version",
            "pass": routed == "evo-d3-v1",
        }
    )
    # 无百分比命中时默认租户仍可能 stable；至少注册存在
    status_rows = rtr.get_rollout_status()
    cases.append(
        {
            "id": "rollout_row_present",
            "pass": any(r.get("skill") == skill for r in status_rows),
        }
    )

    bad = request_evo_canary_cutover(
        candidate_id=cid,
        skill_name=skill,
        from_status="draft",
        router=SkillRouter(),
        actor="d3-suite",
    )
    cases.append(
        {
            "id": "illegal_from_status_fails_clean",
            "pass": bad.get("ok") is False and bad.get("cutover") is False,
        }
    )

    rb = rollback_evo_canary(
        candidate_id=cid,
        skill_name=skill,
        actor="d3-suite",
        evidence_ref="d3-suite",
        router=rtr,
    )
    cases.append(
        {
            "id": "rollback_canary_to_rolled_back",
            "pass": rb.get("ok") is True
            and rb.get("rollback_ok") is True
            and rb.get("status") == "rolled_back"
            and rb.get("production_write") is False,
        }
    )
    cases.append(
        {
            "id": "router_cleared_after_rollback",
            "pass": not any(r.get("skill") == skill for r in rtr.get_rollout_status()),
        }
    )

    cycle = run_evo_canary_cutover_rollback_cycle(
        candidate_id="d3-cand-cycle",
        skill_name="evo.d3.cycle_skill",
        version="evo-d3-cycle",
        actor="d3-suite",
    )
    cases.append(
        {
            "id": "full_cycle_sandbox",
            "pass": cycle.get("ok") is True
            and cycle.get("cycle_complete") is True
            and cycle.get("production_write") is False
            and cycle.get("g1_complete") is False,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "production-deepen-d3",
        "g1_foundation": True,
        "g1_complete": False,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "production_traffic": False,
        "note": "production deepen D3 sandbox SkillRouter cutover/rollback; ≠ gate/E2",
    }


def evaluate_evo_compute_production_deepen_slice3_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """生产加深 D3 门槛门；complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_production_deepen_slice3_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_production_deepen_slice3_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g1_foundation": True,
        "g1_complete": False,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "suite": s,
    }


def run_evo_compute_production_deepen_slice4_suite() -> Dict[str, Any]:
    """生产加深 D4：活台账 HITL 100% + 已测 L4/缓释签批；Gate 宣称恒 false。"""
    from core.harness.evo_compute.candidate_ledger import (
        clear_ledger_for_tests,
        record_human_gate_decision,
    )
    from core.apps.evaluation.evo_compute_deepen_signoff import (
        clear_d4_signoff_for_tests,
        collect_production_deepen_d4_pack,
        evaluate_production_deepen_d4_readiness,
        sign_production_deepen_d4,
    )

    clear_ledger_for_tests()
    clear_d4_signoff_for_tests()
    cases: list = []

    empty = collect_production_deepen_d4_pack(measured=False)
    cases.append(
        {
            "id": "empty_ledger_not_ready",
            "pass": empty.get("pack_ready") is False
            and "hitl_live_100" in (empty.get("missing") or [])
            and empty.get("g3_complete") is False,
        }
    )

    # 缺 levels → L4 unavailable，不可用夹具冒充
    cases.append(
        {
            "id": "missing_levels_unavailable",
            "pass": (empty.get("loops_l4") or {}).get("source") == "unavailable"
            and (empty.get("loops_l4") or {}).get("baseline_missing") is True,
        }
    )

    record_human_gate_decision(
        candidate_id="d4-cand-a",
        status="production",
        actor="owner-a",
        evidence_ref="hg:d4-a",
        persist=False,
    )
    record_human_gate_decision(
        candidate_id="d4-cand-b",
        status="canary",
        actor="owner-b",
        evidence_ref="hg:d4-b",
        persist=False,
    )

    measured_levels = {"governance": 4, "knowledge": 4, "eval": 4, "fde": 4}
    pack_ok = collect_production_deepen_d4_pack(
        levels=measured_levels, measured=True
    )
    cases.append(
        {
            "id": "ledger_hitl_100_and_measured_l4",
            "pass": pack_ok.get("pack_ready") is True
            and pack_ok.get("hitl_live_100") is True
            and pack_ok.get("loops_l4_or_waiver_ok") is True
            and (pack_ok.get("hitl") or {}).get("source") == "ledger"
            and (pack_ok.get("loops_l4") or {}).get("measured") is True
            and pack_ok.get("certified") is False
            and pack_ok.get("e2_claimed") is False,
        }
    )

    # 未测 L4 + 未签缓释 → 不 ready
    gap_pack = collect_production_deepen_d4_pack(
        levels={"governance": 3, "knowledge": 4, "eval": 2, "fde": 3},
        measured=True,
        waiver_signed=False,
    )
    cases.append(
        {
            "id": "gap_without_waiver_not_ready",
            "pass": gap_pack.get("pack_ready") is False
            and "loops_l4_or_waiver_ok" in (gap_pack.get("missing") or []),
        }
    )

    # 未测等级但有效缓释 → L4 侧 ok
    waiver_pack = collect_production_deepen_d4_pack(
        levels={"governance": 3, "knowledge": 4, "eval": 2, "fde": 3},
        measured=False,
        waiver_owner="loop-owner",
        waiver_signed=True,
    )
    cases.append(
        {
            "id": "waiver_path_ok_with_ledger",
            "pass": waiver_pack.get("pack_ready") is True
            and waiver_pack.get("loops_l4_or_waiver_ok") is True
            and bool((waiver_pack.get("loops_l4") or {}).get("waiver", {}).get("valid")),
        }
    )

    # 未 ready 不可签
    bad_sign = sign_production_deepen_d4(
        actor="signer",
        evidence_ref="d4:bad",
        pack=empty,
        persist=False,
    )
    cases.append(
        {
            "id": "sign_rejected_when_pack_not_ready",
            "pass": bad_sign.get("ok") is False
            and bad_sign.get("d4_signed") is False
            and bad_sign.get("error") == "pack_not_ready",
        }
    )

    signed = sign_production_deepen_d4(
        actor="d4-owner",
        evidence_ref="d4:signoff:suite",
        pack=pack_ok,
        persist=False,
    )
    cases.append(
        {
            "id": "sign_ok_sets_d4_signed",
            "pass": signed.get("ok") is True
            and signed.get("d4_signed") is True
            and signed.get("g3_complete") is False
            and signed.get("e2_claimed") is False
            and signed.get("certified") is False,
        }
    )

    ready = evaluate_production_deepen_d4_readiness(pack_ok)
    cases.append(
        {
            "id": "readiness_ready_after_sign",
            "pass": ready.get("ready") is True
            and ready.get("d4_signed") is True
            and ready.get("g3_complete") is False,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "production-deepen-d4",
        "g1_foundation": True,
        "g1_complete": False,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "d4_signed": bool(signed.get("d4_signed")),
        "note": "production deepen D4 live HITL+L4 signoff pack; ≠ gate/E2 claim",
    }


def evaluate_evo_compute_production_deepen_slice4_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """生产加深 D4 门槛门；complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_production_deepen_slice4_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_production_deepen_slice4_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "g1_foundation": True,
        "g1_complete": False,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "d4_signed": bool(s.get("d4_signed")),
        "suite": s,
    }

def run_evo_compute_pso_baseline_suite() -> Dict[str, Any]:
    """PSO 离线基线对照套件；不宣称优于 DE/ES / Gate 完成。"""
    from core.harness.evo_compute.pilots import register_pilot_genomes
    from core.harness.evo_compute.pso import compare_pso_vs_de_es, run_pso_offline

    register_pilot_genomes(persist=False)
    cases: list = []
    gid = "routing.weights.v1"

    pso = run_pso_offline(genome_id=gid, swarm_size=6, iterations=4, seed=7)
    cases.append(
        {
            "id": "pso_offline_ok",
            "pass": pso.get("ok") is True
            and pso.get("algorithm") == "pso"
            and pso.get("baseline_only") is True
            and pso.get("g1_complete") is False
            and pso.get("certified") is False
            and pso.get("e2_claimed") is False
            and pso.get("production_write") is False
            and float((pso.get("gbest") or {}).get("fitness", {}).get("quality") or 0) > 0,
        }
    )
    cases.append(
        {
            "id": "pso_reproducible_and_lineage",
            "pass": pso.get("reproducible_check") is True
            and float(pso.get("lineage_completeness") or 0) >= 1.0,
        }
    )

    pso2 = run_pso_offline(genome_id=gid, swarm_size=6, iterations=4, seed=7)
    cases.append(
        {
            "id": "pso_same_seed_gbest_stable",
            "pass": (pso.get("gbest") or {}).get("fitness", {}).get("quality")
            == (pso2.get("gbest") or {}).get("fitness", {}).get("quality"),
        }
    )

    cmp = compare_pso_vs_de_es(
        genome_id=gid, population_size=6, generations=4, seed=11, de_algorithm="de"
    )
    cases.append(
        {
            "id": "compare_pso_vs_de",
            "pass": cmp.get("ok") is True
            and cmp.get("baseline_only") is True
            and cmp.get("pso_claimed_superior") is False
            and cmp.get("g1_complete") is False
            and "delta_quality_pso_minus_de" in cmp,
        }
    )

    miss = run_pso_offline(genome_id="nonexistent.genome.v0", swarm_size=4, iterations=2)
    cases.append(
        {
            "id": "unknown_genome_fails",
            "pass": miss.get("ok") is False and miss.get("baseline_only") is True,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "pso-baseline",
        "baseline_only": True,
        "g1_foundation": True,
        "g1_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "note": "PSO baseline-only suite; ≠ primary algorithm / gate claim",
    }


def evaluate_evo_compute_pso_baseline_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """PSO 基线门槛门；complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_pso_baseline_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_pso_baseline_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "baseline_only": True,
        "g1_foundation": True,
        "g1_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "suite": s,
    }


def run_evo_compute_production_deepen_slice5_suite() -> Dict[str, Any]:
    """生产加深 D5：D1–D4 + PSO 工程轨收口；Gate 宣称恒 false。"""
    from core.apps.evaluation.evo_compute_deepen_closeout import (
        collect_production_deepen_track_closeout,
        evaluate_production_deepen_track_closeout,
    )

    cases: list = []
    pack = collect_production_deepen_track_closeout(run_suites=True)
    cases.append(
        {
            "id": "track_engineering_complete",
            "pass": pack.get("track_engineering_complete") is True
            and pack.get("g3_complete") is False
            and pack.get("certified") is False
            and pack.get("e2_claimed") is False
            and pack.get("production_write") is False
            and pack.get("production_traffic") is False,
        }
    )
    slices = pack.get("slices") or {}
    for key in ("d1", "d2", "d3", "d4", "pso"):
        cases.append(
            {
                "id": f"slice_{key}_ok",
                "pass": bool((slices.get(key) or {}).get("ok")),
            }
        )

    # 注入 Gate 泄漏 → 收口拒
    leaked = dict(pack.get("slice_detail") or {})
    bad_d1 = dict(leaked.get("d1") or {})
    bad_d1["g3_complete"] = True
    denied = collect_production_deepen_track_closeout(
        d1=bad_d1,
        d2=leaked.get("d2"),
        d3=leaked.get("d3"),
        d4=leaked.get("d4"),
        pso=leaked.get("pso"),
        run_suites=False,
    )
    cases.append(
        {
            "id": "gate_claim_leak_blocks_closeout",
            "pass": denied.get("track_engineering_complete") is False
            and any(
                "gate_claim_leak" in str(m)
                for m in (denied.get("missing") or [])
            ),
        }
    )

    readiness = evaluate_production_deepen_track_closeout(pack)
    cases.append(
        {
            "id": "readiness_ready_not_gate",
            "pass": readiness.get("ok") is True
            and readiness.get("ready") is True
            and readiness.get("g3_complete") is False
            and readiness.get("certified") is False,
        }
    )

    passed = sum(1 for c in cases if c["pass"])
    return {
        "ok": passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
        "slice": "production-deepen-d5",
        "track_engineering_complete": bool(pack.get("track_engineering_complete")),
        "g1_foundation": True,
        "g1_complete": False,
        "g2_complete": False,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "production_traffic": False,
        "pack": pack,
        "note": "production deepen D5 track closeout; ≠ g*_complete / E2 / certified",
    }


def evaluate_evo_compute_production_deepen_slice5_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """生产加深 D5 门槛门；complete/certified/e2 恒 false。

    Args:
        suite: ``run_evo_compute_production_deepen_slice5_suite`` 回执。
    """
    s = suite if suite is not None else run_evo_compute_production_deepen_slice5_suite()
    ok = bool(s.get("ok")) and int(s.get("passed") or 0) == int(s.get("total") or -1)
    return {
        "ok": ok,
        "passed": ok,
        "track_engineering_complete": bool(s.get("track_engineering_complete")),
        "g1_foundation": True,
        "g1_complete": False,
        "g2_complete": False,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "production_traffic": False,
        "suite": s,
    }
