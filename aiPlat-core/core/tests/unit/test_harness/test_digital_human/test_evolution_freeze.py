"""EV18 冻结窗 + RACI Owner≠Approver。"""
from __future__ import annotations

from core.apps.digital_human.service.evolution_freeze import (
    _clear_freeze_for_tests,
    assert_production_write_not_frozen,
    get_evolution_freeze_state,
    set_evolution_freeze,
)
from core.apps.digital_human.service.evolution_raci import (
    assert_approver_separation,
    load_raci_roster,
)
from core.apps.digital_human.service.evolution_status import get_evolution_status_snapshot
from core.harness.evo_compute.canary_bridge import request_evo_canary_cutover


def test_freeze_blocks_global_canary(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_freeze_for_tests()
    assert get_evolution_freeze_state()["active"] is False
    # OD4：须 Owner 或 security_veto（名册角色桩）
    denied = set_evolution_freeze(active=True, actor="ops", reason="promo-week", duration_sec=3600)
    assert denied["ok"] is False
    assert denied["code"] == "evo.freeze_actor_denied"

    on = set_evolution_freeze(
        active=True, actor="security-oncall", reason="promo-week", duration_sec=3600
    )
    assert on["ok"] is True
    assert on["active"] is True
    gate = assert_production_write_not_frozen()
    assert gate["ok"] is False
    assert gate["code"] == "evo.freeze_active"

    blocked = request_evo_canary_cutover(
        candidate_id="frz-1",
        skill_name="evo.freeze.unit",
        from_status="approved",
        use_global_router=True,
        approval_expires_at=9999999999,
    )
    assert blocked["ok"] is False
    assert blocked["error"] == "evo.freeze_active"
    assert blocked["production_write"] is False
    assert blocked["cutover"] is False

    off = set_evolution_freeze(active=False, actor="platform-oncall", reason="done")
    assert off["ok"] is True
    assert off["active"] is False
    assert assert_production_write_not_frozen()["ok"] is True


def test_raci_owner_cannot_approve_alone():
    roster = load_raci_roster()
    assert roster["ok"] is True
    # Workspace may have signed RACI (documentary core_ready); assert schema keys only.
    assert "core_ready_eligible" in roster
    assert isinstance(roster["core_ready_eligible"], bool)
    bad = assert_approver_separation(
        actor="platform-oncall",
        genome_id="routing.weights.v1",
    )
    assert bad["ok"] is False
    assert bad["code"] == "evo.raci_conflict"

    ok = assert_approver_separation(
        actor="evo-approver-exec",
        genome_id="routing.weights.v1",
    )
    assert ok["ok"] is True
    assert ok.get("gap") is False

    waived = assert_approver_separation(
        actor="platform-oncall",
        genome_id="routing.weights.v1",
        conflict_waiver=True,
    )
    assert waived["ok"] is True
    assert waived.get("waived") is True


def test_status_exposes_freeze_and_search_policy(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_freeze_for_tests()
    set_evolution_freeze(active=True, actor="security-oncall", reason="status-check")
    snap = get_evolution_status_snapshot(limit=5)
    assert snap["ok"] is True
    assert snap["freeze"]["active"] is True
    assert snap["freeze_policy"]["policy"] == "security_or_owner"
    assert "security-oncall" in (snap["freeze_policy"].get("actors") or [])
    assert snap["search_policy"]["harness_allow_unmanaged_default"] is True
    assert snap["search_policy"]["facade_allow_unmanaged_default"] is False
    assert "core_ready_eligible" in snap["raci"]
    assert isinstance(snap["raci"]["core_ready_eligible"], bool)
    assert "drills" in snap
