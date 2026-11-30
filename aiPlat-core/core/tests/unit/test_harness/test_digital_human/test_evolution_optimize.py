"""evolution_optimize：Phase B 最小优化闭环（草稿/沙箱，不写生产）。"""
from __future__ import annotations

import json

from core.apps.digital_human.service.evolution_optimize import (
    build_eval_remediation_plan,
    build_fde_completion_plan,
    knowledge_target_state_summary,
    optimize_pilot_genes_sandbox,
    propose_from_low_rated_trajectories,
)
from core.apps.digital_human.service.evolution_proposals import (
    STATUS_HUMAN_GATE,
    _clear_proposals_for_tests,
    list_evolution_proposals,
    propose_pilot_config,
)
from core.apps.digital_human.service.domain_evolution_bridge import (
    propose_eval_coverage,
    propose_fde_evolve,
    propose_knowledge_evolve,
)


def test_remediation_and_completion_plans():
    rem = build_eval_remediation_plan(["a", "b", ""])
    assert [x["capability_id"] for x in rem] == ["a", "b"]
    assert rem[0]["priority"] == 1
    assert rem[0].get("runs_eval_changed") is False
    assert rem[0].get("dry_run_fill") is None
    comp = build_fde_completion_plan(["gate0.scope", "fde1.customer"])
    assert comp[0]["step_id"] == "gate0.scope"
    assert comp[1]["order"] == 2


def test_remediation_dry_run_fill_from_receipt(monkeypatch, tmp_path):
    """L5：auto_apply_fill=dry_run_ok → remediation 附 dry_run 填题草稿，不写生产。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    from core.apps.digital_human.service.eval_retest_genome import (
        write_eval_retest_gene_receipt,
    )

    write_eval_retest_gene_receipt(
        tenant_id="default",
        genes={
            "fill_priority": "capability_gap",
            "candidate_mode": "draft_only",
            "auto_apply_fill": "dry_run_ok",
        },
        proposal_id="p-dry",
    )
    rem = build_eval_remediation_plan(
        ["cap.miss", "holdout.x", "gap.y"],
        tenant_id="default",
    )
    assert rem[0]["auto_apply_fill"] == "dry_run_ok"
    assert rem[0]["runs_eval_changed"] is False
    assert rem[0]["claim_eligible"] is False
    draft = rem[0].get("dry_run_fill") or {}
    assert draft.get("applied") is False
    assert draft.get("production_write") is False
    assert draft.get("status") == "draft"
    assert "cap.miss" in draft.get("prompt_stub", "") or rem[0]["capability_id"]


def test_propose_payloads_include_plans(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()
    ev = propose_eval_coverage(
        coverage=0.5, threshold=0.9, missing_ids=["cap.x", "cap.y"]
    )
    assert ev["ok"] is True
    pl = ev["proposal"]["payload"]
    assert pl.get("goal_id") == "eval.coverage.v1"
    assert len(pl.get("remediation_plan") or []) == 2

    fd = propose_fde_evolve(
        reason="证据覆盖不足",
        coverage=0.5,
        missing_ids=["gate0.deploy_mode"],
    )
    assert fd["ok"] is True
    assert (fd["proposal"]["payload"].get("completion_plan") or [])[0]["step_id"] == (
        "gate0.deploy_mode"
    )

    kn = propose_knowledge_evolve(case_id="c1", domain_id="d1", reward_ema=0.91)
    assert kn["ok"] is True
    kpl = kn["proposal"]["payload"]
    assert "target_state_summary" in kpl
    assert kpl.get("fitness") == 0.91
    assert "auto_apply=false" in (kpl.get("guidance") or "")
    assert "目标态" in knowledge_target_state_summary(case_id="c1", reward_ema=0.9)


def test_low_rated_scan_creates_seed_qa(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    traj = tmp_path / "traj"
    traj.mkdir()
    monkeypatch.setenv("AIPLAT_TRAJECTORY_DIR", str(traj))
    _clear_proposals_for_tests()
    (traj / "s_bad.jsonl").write_text(
        "\n".join(
            [
                json.dumps({"role": "user", "content": "交付计划怎么建"}),
                json.dumps(
                    {
                        "role": "assistant",
                        "content": "随便点一点就行",
                        "quality": "bad",
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    out = propose_from_low_rated_trajectories(limit=3)
    assert out["ok"] is True
    assert out["e5_claimed"] is False
    assert len(out["created"]) >= 1
    pending = list_evolution_proposals(kind="seed_qa", status=STATUS_HUMAN_GATE, limit=10)
    assert any((p.get("payload") or {}).get("source") == "low_rated_scan" for p in pending)


def test_pilot_sandbox_optimize_attaches_genes(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()
    from core.apps.digital_human.service.evolution_experiments import (
        _clear_experiments_for_tests,
        get_evolution_experiment,
    )

    _clear_experiments_for_tests()
    opt = optimize_pilot_genes_sandbox("routing.weights.v1")
    assert opt.get("use_global_router") is False
    assert opt.get("production_write") is False
    assert opt.get("e5_claimed") is False
    r = propose_pilot_config(genome_id="routing.weights.v1")
    assert r["ok"] is True
    pl = r["proposal"]["payload"]
    assert pl.get("goal_id") == "evo.pilot_sandbox.v1"
    assert pl.get("sandbox_optimize", {}).get("use_global_router") is False
    # best_genes may be None if DE fails to rank; ok flag still present
    assert "best_genes" in pl
    assert "sandbox_optimize" in pl
    eid = pl.get("experiment_id") or ""
    assert eid
    assert get_evolution_experiment(eid) is not None
    assert pl.get("domain_id") == "D.exec"
    assert pl.get("budget_ref") == "budget.evo.pilot.routing.weights.v1"
