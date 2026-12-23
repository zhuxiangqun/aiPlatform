"""P0-R：release_input normalize + veto。"""
from __future__ import annotations

from core.apps.eval.service.release_input import (
    apply_release_input_veto,
    normalize_release_input,
)


def test_normalize_clamps_accuracy_claim():
    ri = normalize_release_input(
        {
            "verification": {"skill_pack_id": "v1", "pack_pass": True},
            "honesty": {"accuracy_claim": True},
        }
    )
    assert ri is not None
    assert ri["honesty"]["accuracy_claim"] is False
    assert ri.get("_accuracy_claim_spoof_rejected") is True


def test_veto_on_pack_pass_false_release_only():
    base = {
        "decision": "advisory_pass",
        "engineering_pass": True,
        "gate_claim": False,
        "accuracy_claim": False,
        "note": "ok",
    }
    ri = normalize_release_input(
        {
            "verification": {"pack_pass": False},
            "contract_gates": {"skill_routing_has_files": True},
        }
    )
    out, reasons = apply_release_input_veto(
        decision_info=base, release_input=ri, mode="release"
    )
    assert out["decision"] == "fail"
    assert out["engineering_pass"] is False
    assert "verification_pack_pass_false" in reasons

    # pr 模式不介入
    out2, reasons2 = apply_release_input_veto(
        decision_info=base, release_input=ri, mode="pr"
    )
    assert out2["decision"] == "advisory_pass"
    assert reasons2 == []


def test_veto_skill_routing_and_intent():
    ri = normalize_release_input(
        {
            "verification": {"pack_pass": True},
            "contract_gates": {
                "skill_routing_has_files": False,
                "harness_intent_present": False,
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
    assert "contract_harness_intent_missing" in reasons


def test_no_input_passthrough():
    out, reasons = apply_release_input_veto(
        decision_info={"decision": "pass", "engineering_pass": True},
        release_input=None,
        mode="release",
    )
    assert out["decision"] == "pass"
    assert reasons == []
