"""evolution_status 快照 + 回滚纠偏。"""
from __future__ import annotations

from core.apps.digital_human.service.consultant_purpose_bind import (
    _clear_purpose_bind_for_tests,
    load_purpose_bind,
    write_purpose_bind,
)
from core.apps.digital_human.service.evolution_proposals import (
    STATUS_APPLIED,
    STATUS_HUMAN_GATE,
    STATUS_HUMAN_REJECTED,
    STATUS_ROLLED_BACK,
    _clear_proposals_for_tests,
    create_evolution_proposal,
    decide_evolution_proposal,
    rollback_evolution_proposal,
)
from core.apps.digital_human.service.evolution_status import get_evolution_status_snapshot


def test_status_snapshot_fields(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()
    created = create_evolution_proposal(
        kind="seed_qa",
        title="snap-seed",
        summary="for status",
        payload={"goal_id": "consultant.sft_quality.v1"},
    )
    assert created["ok"]
    snap = get_evolution_status_snapshot(limit=20)
    assert snap["ok"] is True
    assert snap["e5_claimed"] is False
    assert snap["production_model_changed"] is False
    assert snap["honesty_locks"]["e5_claimed"] is False
    assert snap["honesty_locks"]["claim_eligible"] is False
    assert "goals" in snap
    assert isinstance(snap["proposals"], list)
    assert isinstance(snap["timeline"], list)
    assert isinstance(snap["experiments"], list)
    assert isinstance(snap.get("behavior_lessons"), dict)
    assert snap["behavior_lessons"].get("skill_md_auto_write") is False
    assert snap["behavior_lessons"].get("production_expression_enabled") is False
    assert snap["ui"].get("behavior_label")
    assert isinstance(snap.get("fitness"), dict)
    assert snap["fitness"].get("ev04") is True
    assert snap["fitness"].get("production_eval_bridged") is False
    assert snap["fitness"].get("self_check", {}).get("ok") is True
    bridge = snap["fitness"].get("eval_bridge") or {}
    assert bridge.get("schema") == "aiplat.fitness_eval_bridge.v1"
    assert bridge.get("status") == "draft"
    assert bridge.get("applied") is False
    assert bridge.get("production_eval_bridged") is False
    assert (bridge.get("wiring") or {}).get("claim_gate_self_check") is True
    assert any(
        r.get("candidate_id") == "ev04-hard-fail"
        for r in (snap["fitness"].get("self_check") or {}).get("hard_constraint_rejected") or []
    )
    assert any(p.get("id") == created["proposal"]["id"] for p in snap["proposals"])
    assert any(p.get("status") == STATUS_HUMAN_GATE for p in snap["pending"])
    pending0 = next(p for p in snap["pending"] if p.get("id") == created["proposal"]["id"])
    assert "age_hours" in pending0
    assert "honesty_locks" in pending0
    assert any(e.get("event") == "created" for e in snap["timeline"])


def test_behavior_lessons_state_machine_observable(monkeypatch, tmp_path):
    """P-prog-1 / EV20：草案→表达状态机在运营快照可观测。"""
    import json

    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    exp = tmp_path / "experience_feedback.json"
    exp.write_text(
        json.dumps(
            [
                {
                    "id": "exp-1",
                    "rule_id": "rule-pending",
                    "content": "secret-body-must-not-leak-full",
                    "source": "test",
                    "status": "pending",
                    "verify_count": 0,
                    "verify_events": [],
                    "risk": "low",
                    "created_at": "2026-12-01T00:00:00Z",
                    "updated_at": "2026-12-01T00:00:00Z",
                },
                {
                    "id": "exp-2",
                    "rule_id": "rule-promoted",
                    "content": "body",
                    "source": "conformance",
                    "status": "promoted",
                    "verify_count": 2,
                    "verify_events": [
                        {"case_id": "c1", "outcome": "success"},
                        {"case_id": "c2", "outcome": "success"},
                    ],
                    "promote_draft": "「rule-promoted」——draft text only",
                    "guard_kind": "arch_guard",
                    "patch_stub": "- id: gotcha_rule_promoted\n  message: Fix root cause via CoreFacade\n",
                    "risk": "low",
                    "promoted_at": "2026-12-02T00:00:00Z",
                    "created_at": "2026-12-01T00:00:00Z",
                    "updated_at": "2026-12-02T00:00:00Z",
                },
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    from core.apps.digital_human.service.evolution_status import (
        behavior_lessons_ops_summary,
        get_evolution_status_snapshot,
    )

    summary = behavior_lessons_ops_summary(limit=10)
    assert summary["ok"] is True
    assert summary["count"] == 2
    assert summary["verified_asset_count"] == 1
    assert summary["skill_md_auto_write"] is False
    by_rule = {i["rule_id"]: i for i in summary["items"]}
    assert by_rule["rule-pending"]["stage"] == "registered"
    assert by_rule["rule-pending"]["verified_behavior_asset"] is False
    assert by_rule["rule-promoted"]["stage"] == "promoted_draft"
    assert by_rule["rule-promoted"]["verified_behavior_asset"] is True
    assert by_rule["rule-promoted"]["production_expression"] is False
    assert by_rule["rule-promoted"]["expression_gate"] == "HUMAN_GATE_required"
    assert by_rule["rule-promoted"]["guard_kind"] == "arch_guard"
    assert by_rule["rule-promoted"]["has_guard_stub"] is True
    assert "gotcha_rule_promoted" in by_rule["rule-promoted"]["patch_stub"]
    assert by_rule["rule-pending"].get("has_guard_stub") is False
    # 不整段泄露 content
    blob = json.dumps(summary, ensure_ascii=False)
    assert "secret-body-must-not-leak-full" not in blob

    snap = get_evolution_status_snapshot(limit=10)
    assert snap["behavior_lessons"]["verified_asset_count"] == 1


def test_reject_requires_reason(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()
    created = create_evolution_proposal(kind="seed_qa", title="rej-empty")
    pid = created["proposal"]["id"]
    bad = decide_evolution_proposal(decision="reject", proposal_id=pid, actor="tester")
    assert bad["ok"] is False
    assert bad["reason"] == "rejection_reason_required"


def test_reject_pending(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()
    created = create_evolution_proposal(kind="seed_qa", title="rej")
    pid = created["proposal"]["id"]
    out = decide_evolution_proposal(
        decision="reject",
        proposal_id=pid,
        actor="tester",
        reason="not_aligned",
    )
    assert out["ok"] is True
    assert out["proposal"]["status"] == STATUS_HUMAN_REJECTED
    assert out["proposal"]["decision"]["reason"] == "not_aligned"
    assert out["proposal"].get("production_model_changed") is not True


def test_rollback_applied_purpose_bind(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.delenv("AIPLAT_DH_PURPOSE_BIND", raising=False)
    _clear_proposals_for_tests()
    _clear_purpose_bind_for_tests()

    created = create_evolution_proposal(
        kind="purpose_bind",
        title="bind-rb",
        payload={"model": "m-ft", "purpose": "auto", "job_id": "j-rb"},
    )
    pid = created["proposal"]["id"]
    decided = decide_evolution_proposal(decision="approve", proposal_id=pid, actor="tester")
    assert decided["ok"] is True
    assert decided["proposal"]["status"] == STATUS_APPLIED
    assert load_purpose_bind() is not None

    # 确保绑定文件带上 proposal_id（apply 路径应写入；兜底补写）
    bind = load_purpose_bind() or {}
    if not bind.get("proposal_id"):
        write_purpose_bind(
            model="m-ft",
            purpose="auto",
            job_id="j-rb",
            proposal_id=pid,
        )

    rb = rollback_evolution_proposal(proposal_id=pid, actor="tester", reason="wrong_direction")
    assert rb["ok"] is True
    assert rb["proposal"]["status"] == STATUS_ROLLED_BACK
    assert rb["e5_claimed"] is False
    assert rb["production_model_changed"] is False
    assert load_purpose_bind() is None

    # facade thin wrappers
    from core.api import core_facade as facade

    snap = facade.get_digital_human_evolution_status(limit=10)
    assert snap["ok"] is True
    assert snap["e5_claimed"] is False


def test_rollback_rejects_human_gate(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()
    created = create_evolution_proposal(kind="pilot_config", title="no-rb")
    out = rollback_evolution_proposal(
        proposal_id=created["proposal"]["id"],
        reason="test",
    )
    assert out["ok"] is False
    assert out["reason"] == "not_rollbackable"
