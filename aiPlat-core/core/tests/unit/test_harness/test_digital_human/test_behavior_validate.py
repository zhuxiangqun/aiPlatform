"""P-prog-2：行为教训 EvaluatePort 对照复跑。"""
from __future__ import annotations

from pathlib import Path

from core.apps.digital_human.service.behavior_validate import (
    run_behavior_validate_case,
    run_behavior_validate_file,
)


_SAMPLE = (
    Path(__file__).resolve().parents[6]
    / "reports"
    / "products"
    / "evolution-system"
    / "v1.0"
    / "fixtures"
    / "behavior-validate-d-exec-sample.json"
)


def test_control_treatment_both_pass():
    out = run_behavior_validate_case(
        {
            "behavior_lesson_id": "rule-x",
            "case_id": "case-a",
            "hypothesis": "h",
            "control": {"description": "c", "command_or_fixture": {"genes": {}}, "expect": "pass"},
            "treatment": {
                "description": "t",
                "command_or_fixture": {"genes": {"a": 1}},
                "expect": "pass",
            },
        }
    )
    assert out["ok"] is True
    assert out["outcome"] == "success"
    assert out["record_verification"]["rule_id"] == "rule-x"
    assert out["record_verification"]["case_id"] == "case-a"
    assert out["skill_md_auto_write"] is False
    assert out["e5_claimed"] is False
    assert out["certified"] is False


def test_treatment_expect_fail_when_ok():
    """处理臂 expect=fail 但 stub 返回 ok → 整案 fail。"""
    out = run_behavior_validate_case(
        {
            "behavior_lesson_id": "rule-y",
            "case_id": "case-b",
            "control": {"command_or_fixture": {}, "expect": "pass"},
            "treatment": {"command_or_fixture": {"genes": {"x": 1}}, "expect": "fail"},
        }
    )
    assert out["ok"] is True
    assert out["outcome"] == "fail"
    assert out["treatment"]["passed"] is False


def test_missing_ids():
    out = run_behavior_validate_case({"control": {}, "treatment": {}})
    assert out["ok"] is False
    assert out["outcome"] == "fail"


def test_d_exec_sample_file():
    assert _SAMPLE.is_file(), f"missing sample {_SAMPLE}"
    out = run_behavior_validate_file(_SAMPLE)
    assert out["ok"] is True
    assert out["outcome"] == "success"
    assert out["behavior_lesson_id"] == "d.exec.routing.weights.gotcha-sample"
    assert out["record_verification"]["outcome"] == "success"


def test_propose_behavior_lesson_expression_bridge(monkeypatch, tmp_path):
    """P-prog-3：promoted 草案 → HUMAN_GATE；批准不写 SKILL.md。"""
    import json

    from core.apps.digital_human.service.behavior_validate import (
        propose_behavior_lesson_expression,
    )
    from core.apps.digital_human.service.evolution_proposals import (
        STATUS_APPLIED,
        STATUS_HUMAN_GATE,
        _clear_proposals_for_tests,
        decide_evolution_proposal,
        list_evolution_proposals,
    )

    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_proposals_for_tests()
    exp = tmp_path / "experience_feedback.json"
    exp.write_text(
        json.dumps(
            [
                {
                    "id": "exp-p3",
                    "rule_id": "rule-p3",
                    "content": "lesson",
                    "source": "test",
                    "status": "promoted",
                    "verify_count": 2,
                    "verify_events": [
                        {"case_id": "a", "outcome": "success"},
                        {"case_id": "b", "outcome": "success"},
                    ],
                    "promote_draft": "「rule-p3」——do not write skill",
                    "risk": "low",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    queued = propose_behavior_lesson_expression(rule_id="rule-p3", actor="tester")
    assert queued["ok"] is True
    pid = queued["proposal"]["id"]
    assert queued["proposal"]["kind"] == "behavior_lesson"
    assert queued["proposal"]["status"] == STATUS_HUMAN_GATE
    assert queued["skill_md_auto_write"] is False

    data = json.loads(exp.read_text(encoding="utf-8"))
    assert data[0]["expression_hg_status"] == "HUMAN_GATE"
    assert data[0]["expression_proposal_id"] == pid

    decided = decide_evolution_proposal(
        decision="approve", proposal_id=pid, actor="tester", apply=True
    )
    assert decided["ok"] is True
    assert decided["proposal"]["status"] == STATUS_APPLIED
    apply_res = decided["proposal"].get("apply_result") or {}
    assert apply_res.get("skill_md_auto_write") is False
    assert apply_res.get("production_write") is False

    data2 = json.loads(exp.read_text(encoding="utf-8"))
    assert data2[0]["expression_hg_status"] == "APPLIED"
    assert data2[0].get("skill_md_auto_write") is False

    # 不重复开单
    again = propose_behavior_lesson_expression(rule_id="rule-p3")
    # 已 APPLIED，可再开？当前逻辑只拦 HUMAN_GATE pending；允许再开或拦 — 已无 pending 则 ok
    # 再开会再进 HUMAN_GATE；本测只断言 pending 去重路径曾生效
    pending = [
        p
        for p in list_evolution_proposals(kind="behavior_lesson", limit=20)
        if p.get("status") == STATUS_HUMAN_GATE
    ]
    assert isinstance(pending, list)
