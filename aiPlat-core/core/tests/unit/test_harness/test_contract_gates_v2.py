"""Harness V2：契约/分支健壮性 → release_input.contract_gates。"""
from __future__ import annotations

from core.apps.eval.service.release_input import (
    apply_release_input_veto,
    run_v2_and_normalize_release_input,
)
from core.harness.meta.contract_gates_v2 import run_contract_robustness_v2


def test_v2_pass_complete_context():
    result = run_contract_robustness_v2(
        context={
            "skill_files": {"demo_skill"},
            "architecture": {
                "skill_routing": {"demo_skill": "worker"},
                "harness_intent": {"parallelism": "serial"},
            },
        }
    )
    assert result["ok"] is True
    assert result["gates_pass"] is True
    assert result["contract_gates"]["skill_routing_has_files"] is True
    assert result["contract_gates"]["harness_intent_present"] is True
    assert result["accuracy_claim"] is False


def test_v2_fail_missing_routing_files():
    result = run_contract_robustness_v2(
        context={
            "skill_files": set(),
            "architecture": {
                "skill_routing": {"missing_skill": "a"},
                "harness_intent": {"parallelism": "serial"},
            },
        }
    )
    assert result["gates_pass"] is False
    assert result["contract_gates"]["skill_routing_has_files"] is False
    assert "skill_routing_has_files" in result["failed_check_ids"]


def test_v2_fail_placeholder_routing():
    result = run_contract_robustness_v2(
        context={
            "skill_files": {"__placeholder__"},
            "architecture": {
                "skill_routing": {"__placeholder__": "a"},
                "harness_intent": {"parallelism": "serial"},
            },
        }
    )
    assert result["gates_pass"] is False
    assert "branch_no_placeholder_routing" in result["failed_check_ids"]
    assert result["contract_gates"]["skill_routing_has_files"] is False


def test_v2_fail_empty_catalog_with_routing():
    result = run_contract_robustness_v2(
        context={
            "skill_files": {"demo_skill"},
            "architecture": {
                "skill_routing": {"demo_skill": "a"},
                "skills": [],
                "harness_intent": {"parallelism": "serial"},
            },
        }
    )
    assert result["gates_pass"] is False
    assert "branch_empty_catalog" in result["failed_check_ids"]
    assert result["contract_gates"]["skill_routing_has_files"] is False


def test_v2_fail_missing_harness_intent():
    result = run_contract_robustness_v2(
        context={
            "skill_files": {"demo_skill"},
            "architecture": {"skill_routing": {"demo_skill": "a"}},
        }
    )
    assert result["gates_pass"] is False
    assert result["contract_gates"]["harness_intent_present"] is False


def test_v2_placeholder_folds_into_release_veto():
    _v2, ri = run_v2_and_normalize_release_input(
        context={
            "skill_files": {"__placeholder__"},
            "architecture": {
                "skill_routing": {"__placeholder__": "a"},
                "harness_intent": {"parallelism": "serial"},
            },
        }
    )
    out, reasons = apply_release_input_veto(
        decision_info={"decision": "pass", "engineering_pass": True, "note": ""},
        release_input=ri,
        mode="release",
    )
    assert out["decision"] == "fail"
    assert "contract_skill_routing_missing_files" in reasons


def test_v2_normalize_release_input():
    v2, ri = run_v2_and_normalize_release_input(
        context={
            "skill_files": {"demo_skill"},
            "architecture": {
                "skill_routing": {"demo_skill": "a"},
                "harness_intent": {"parallelism": "serial"},
            },
        }
    )
    assert v2["gates_pass"] is True
    assert ri is not None
    assert ri["contract_gates"]["skill_routing_has_files"] is True
    assert ri["contract_gates"]["harness_intent_present"] is True
    assert ri["honesty"]["accuracy_claim"] is False
