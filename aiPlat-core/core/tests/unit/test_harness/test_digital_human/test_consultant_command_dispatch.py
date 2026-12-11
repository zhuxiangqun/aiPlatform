"""A0：薄 dispatch / 鉴权 / 口令命中 / decide-apply 拆分负例。"""

from __future__ import annotations

import asyncio

import pytest


@pytest.fixture(autouse=True)
def _force_reload_registry(monkeypatch):
    import core.apps.digital_human.service.consultant_command_dispatch as d

    d._cached_cmds = None
    # A0 已退出：默认 v2（须显式 elevated scope）；个别用例可再改回 v1
    monkeypatch.setenv("AIPLAT_XIAOZHU_AGENT_REV", "v2")
    yield
    d._cached_cmds = None


def test_load_commands_has_domain_scan():
    from core.apps.digital_human.service.consultant_command_dispatch import load_commands

    ids = {c["id"] for c in load_commands(force=True)}
    assert "evo.domain_scan" in ids
    assert "evo.apply" in ids
    assert "evo.approve_by_index" in ids


def test_resolve_scan_utterance():
    from core.apps.digital_human.service.consultant_command_dispatch import resolve_command_id

    assert resolve_command_id("扫描领域进化。") == "evo.domain_scan"
    assert resolve_command_id("准备试点提案") == "evo.pilot_ensure"


def test_dispatch_denied_without_actor():
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    out = dispatch("evo.domain_scan", DispatchContext(tenant_id="t1", actor_id=""))
    assert out["result_code"] == "denied"
    assert out["e5_claimed"] is False
    assert out["production_model_changed"] is False
    assert out.get("as_of")
    assert out["command_id"] == "evo.domain_scan"
    assert out["tenant_id"] == "t1"


def test_status_query_denied_without_actor():
    """§8.2：无 JWT 调 status_query → denied。"""
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    out = dispatch("evo.status_query", DispatchContext(tenant_id="t1", actor_id=""))
    assert out["result_code"] == "denied"
    assert out["e5_claimed"] is False


def test_elevated_denied_with_read_only_scopes():
    """§8.2：有 actor 但仅 evolution:read → domain_scan/pilot_ensure denied。"""
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    for cid in ("evo.domain_scan", "evo.pilot_ensure"):
        out = dispatch(
            cid,
            DispatchContext(
                actor_id="viewer1",
                tenant_id="t1",
                scopes=["evolution:read"],
            ),
        )
        assert out["result_code"] == "denied", cid


def test_v2_elevated_denied_with_empty_scopes():
    """A0 退出后默认 v2：有 actor、scopes 空 → elevated 仍 denied（删双跑软信任）。"""
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    out = dispatch(
        "evo.domain_scan",
        DispatchContext(actor_id="u1", tenant_id="t1", scopes=[]),
    )
    assert out["result_code"] == "denied"


def test_unknown_command_not_found():
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    out = dispatch(
        "evo.forged_command",
        DispatchContext(actor_id="u1", tenant_id="t1", scopes=["evolution:decide"]),
    )
    assert out["result_code"] == "not_found"
    assert out["e5_claimed"] is False


def test_apply_non_approved_conflicts(monkeypatch):
    """§8.2：对非 APPROVED 调 evo.apply → conflict。"""
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    monkeypatch.setattr(
        "core.apps.digital_human.service.evolution_proposals.apply_approved_evolution_proposal",
        lambda **_k: {"ok": False, "reason": "not_approved", "status": "HUMAN_GATE"},
    )
    out = dispatch(
        "evo.apply",
        DispatchContext(
            actor_id="approver1",
            tenant_id="t1",
            scopes=["evolution:apply"],
            params={"proposal_id": "p1", "reason": "land"},
        ),
    )
    assert out["result_code"] == "conflict"


def test_dispatch_domain_scan_ok(monkeypatch):
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    monkeypatch.setattr(
        "core.apps.digital_human.service.domain_evolution_bridge.scan_domain_evolution_proposals",
        lambda **_k: {"created": ["a"], "skipped": [], "pending": 2},
    )
    out = dispatch(
        "evo.domain_scan",
        DispatchContext(actor_id="u1", tenant_id="t1", scopes=["evolution:decide"]),
    )
    assert out["ok"] is True
    assert out["result_code"] == "ok"
    assert "领域进化扫描完成" in out["reply"]
    assert out["production_model_changed"] is False


def test_decide_must_not_write_applied(monkeypatch):
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    monkeypatch.setattr(
        "core.apps.digital_human.service.evolution_proposals.decide_evolution_proposal",
        lambda **_k: {
            "ok": True,
            "proposal": {"id": "p1", "title": "t", "status": "APPROVED"},
        },
    )
    out = dispatch(
        "evo.decide",
        DispatchContext(
            actor_id="approver1",
            tenant_id="t1",
            scopes=["evolution:decide"],
            params={"decision": "approve", "proposal_id": "p1", "reason": "approve"},
        ),
    )
    assert out["ok"] is True
    assert out["status"] == "APPROVED"


def test_rollback_approved_conflicts(monkeypatch):
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    monkeypatch.setattr(
        "core.apps.digital_human.service.evolution_proposals.rollback_evolution_proposal",
        lambda **_k: {"ok": False, "reason": "not_rollbackable", "status": "APPROVED"},
    )
    out = dispatch(
        "evo.rollback",
        DispatchContext(
            actor_id="approver1",
            tenant_id="t1",
            scopes=["evolution:decide"],
            params={"proposal_id": "p1", "reason": "undo"},
        ),
    )
    assert out["result_code"] == "conflict"


def test_voice_pipeline_scan_via_dispatch(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.apps.digital_human.service.voice_pipeline as vp

    monkeypatch.setattr(
        "core.apps.digital_human.service.domain_evolution_bridge.scan_domain_evolution_proposals",
        lambda **_k: {"created": ["p1"], "skipped": [], "pending": 1},
    )
    monkeypatch.setattr(
        "core.harness.integration.get_agent_registry",
        lambda: (_ for _ in ()).throw(AssertionError("must not call agent")),
    )
    answer, audio, _meta = asyncio.run(
        vp.generate_answer("扫描领域进化。", actor_id="tester", scopes=["evolution:decide"])
    )
    assert "领域进化扫描完成" in answer
    assert "新建 1" in answer
    assert audio == b""


def test_voice_pipeline_scan_denied_without_actor(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.apps.digital_human.service.voice_pipeline as vp

    called = {"scan": False}

    def _scan(**_k):
        called["scan"] = True
        return {"created": [], "skipped": [], "pending": 0}

    monkeypatch.setattr(
        "core.apps.digital_human.service.domain_evolution_bridge.scan_domain_evolution_proposals",
        _scan,
    )
    answer, _, _meta = asyncio.run(vp.generate_answer("扫描领域进化。", actor_id=""))
    assert called["scan"] is False
    assert "未登录" in answer


def test_ws_evolution_decide_goes_through_dispatch_not_direct_apply(monkeypatch, tmp_path):
    """结构化 decide 经 dispatch 时 apply=False，不得直接落到 APPLIED。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    from core.apps.digital_human.service.consultant_command_dispatch import (
        DispatchContext,
        dispatch,
    )

    seen = {}

    def _decide(**k):
        seen["apply"] = k.get("apply")
        return {
            "ok": True,
            "proposal": {"id": "p1", "title": "t", "status": "APPROVED"},
        }

    monkeypatch.setattr(
        "core.apps.digital_human.service.evolution_proposals.decide_evolution_proposal",
        _decide,
    )
    out = dispatch(
        "evo.decide",
        DispatchContext(
            actor_id="u1",
            tenant_id="t1",
            scopes=["evolution:decide"],
            params={"decision": "approve", "proposal_id": "p1", "reason": "approve"},
        ),
    )
    assert seen.get("apply") is False
    assert out["ok"] is True
    assert out["status"] == "APPROVED"
