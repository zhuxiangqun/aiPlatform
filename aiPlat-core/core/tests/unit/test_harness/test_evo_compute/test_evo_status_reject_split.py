"""EV02：safety_rejected / human_rejected 分词。"""
from __future__ import annotations

from core.harness.evo_compute.status import (
    advance_candidate_status,
    can_transition,
    map_legacy_reject,
)


def test_map_legacy_reject_by_from_status():
    assert map_legacy_reject(from_status="ranked", to_status="rejected") == "safety_rejected"
    assert (
        map_legacy_reject(from_status="human_gate", to_status="rejected") == "human_rejected"
    )
    assert map_legacy_reject(from_status="ranked", to_status="safety_passed") == "safety_passed"


def test_advance_maps_bare_rejected():
    safety = advance_candidate_status(
        candidate_id="c1",
        from_status="ranked",
        to_status="rejected",
        actor="system_policy",
    )
    assert safety["ok"] is True
    assert safety["status"] == "safety_rejected"
    assert safety.get("mapped_from_rejected") is True

    human = advance_candidate_status(
        candidate_id="c2",
        from_status="human_gate",
        to_status="rejected",
        actor="evo-approver-exec",
    )
    assert human["ok"] is True
    assert human["status"] == "human_rejected"

    assert can_transition("human_gate", "human_rejected") is True
    assert can_transition("ranked", "safety_rejected") is True
