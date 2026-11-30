"""EV12 Neg-PW · EV13 Neg-AIS · EV14 stub host。"""
from __future__ import annotations

from core.apps.digital_human.service.evolution_production_auth import (
    _clear_auth_for_tests,
    assert_production_write_authorized,
    issue_production_write_auth,
    revoke_production_write_auth,
)
from core.harness.evo_compute.ais import attempt_ais_auto_repair, assert_ais_detect_only
from core.harness.evo_compute.canary_bridge import request_evo_canary_cutover
from core.harness.evo_compute.stub_host import run_stub_host_journey


def test_neg_pw_global_canary_requires_auth(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_auth_for_tests()
    denied = request_evo_canary_cutover(
        candidate_id="pw-1",
        skill_name="evo.pw.unit",
        from_status="approved",
        use_global_router=True,
        approval_expires_at=9999999999,
    )
    assert denied["ok"] is False
    assert denied["error"] == "evo.production_write_denied"
    assert denied["production_write"] is False

    issued = issue_production_write_auth(
        actor="security-oncall",
        scope="canary_global_router",
        candidate_id="pw-1",
        skill_name="evo.pw.unit",
        reason="unit-test-auth",
        ttl_sec=3600,
    )
    assert issued["ok"] is True
    auth_id = issued["auth"]["auth_id"]
    ok_gate = assert_production_write_authorized(
        auth_id=auth_id,
        scope="canary_global_router",
        candidate_id="pw-1",
        skill_name="evo.pw.unit",
    )
    assert ok_gate["ok"] is True

    # 全局路由仍会触达 SkillRouter；授权通过后门禁后可能 cutover
    cut = request_evo_canary_cutover(
        candidate_id="pw-1",
        skill_name="evo.pw.unit",
        from_status="approved",
        use_global_router=True,
        approval_expires_at=9999999999,
        production_auth_id=auth_id,
    )
    # 状态机可能因候选未预置失败；但不得再报 production_write_denied
    assert cut.get("error") != "evo.production_write_denied"

    rev = revoke_production_write_auth(auth_id=auth_id, actor="security-oncall", reason="done")
    assert rev["ok"] is True
    after = assert_production_write_authorized(auth_id=auth_id)
    assert after["ok"] is False


def test_neg_ais_forbids_auto_repair_production():
    bad = assert_ais_detect_only(auto_repair=True, production_write=True)
    assert bad["ok"] is False
    assert bad["code"] == "evo.ais_auto_repair_forbidden"
    out = attempt_ais_auto_repair(production_write=True, auto_repair=True)
    assert out["ok"] is False
    assert out["error"] == "evo.ais_auto_repair_forbidden"
    assert out["production_write"] is False
    assert out["auto_remediate"] is False


def test_stub_host_journey(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    j = run_stub_host_journey()
    assert j["ok"] is True
    assert j["status"] == "HUMAN_GATE"
    assert j["neg_pl_ok"] is True
    assert j["neg_pw_ok"] is True
    assert j["production_write"] is False
    assert j["ev14_certified"] is False
