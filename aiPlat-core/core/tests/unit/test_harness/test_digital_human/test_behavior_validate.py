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
