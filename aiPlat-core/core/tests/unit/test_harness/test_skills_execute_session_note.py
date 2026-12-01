"""default-path：skills.execute / workspace.skills.execute 登记 note_external_resume。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


def _skill_req(*, session_id: str, skill_input=None):
    return SimpleNamespace(
        input=skill_input if skill_input is not None else {"q": "hi"},
        context={"session_id": session_id, "actor_id": "tester"},
        mode="inline",
        options={"trial": True},
    )


@pytest.mark.asyncio
async def test_engine_skill_execute_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_skill_exec"
    rid = "run_skill_exec"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import engine_skills as sk_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        sk_mod,
        "_inject_http_request_context",
        lambda payload, *_a, **_k: payload,
    )
    monkeypatch.setattr(sk_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )
    harness = MagicMock()
    harness.execute = AsyncMock(
        return_value=SimpleNamespace(run_id=rid, status="ok", payload={}, http_status=200)
    )
    monkeypatch.setattr(sk_mod, "get_harness", lambda: harness)
    monkeypatch.setattr(
        sk_mod,
        "wrap_execution_result_as_run_summary",
        lambda _r: {"run_id": rid, "status": "completed", "ok": True},
    )
    monkeypatch.setattr(sk_mod, "_audit_execute", AsyncMock())

    http = SimpleNamespace()
    out = await sk_mod.execute_skill(
        "demo_skill",
        _skill_req(session_id=sid),
        http,
        rt=None,
    )
    body = getattr(out, "body", None)
    if body is not None:
        import json

        content = json.loads(body.decode() if isinstance(body, (bytes, bytearray)) else body)
    else:
        content = out
    assert content.get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "skills.execute"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workspace_skill_execute_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_ws_skill_exec"
    rid = "run_ws_skill_exec"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import workspace_skills as wsk_mod
    from core.harness.execution.session_events import get_events

    skill = SimpleNamespace(id="ws_skill", name="ws_skill", metadata={})
    mgr = MagicMock()
    mgr.get_skill = AsyncMock(return_value=skill)
    mgr.compute_skill_signature_verification = MagicMock(return_value={})
    monkeypatch.setattr(wsk_mod, "_ws_skill_mgr", lambda _rt=None: mgr)
    monkeypatch.setattr(
        wsk_mod,
        "_governance_publish_gate",
        lambda *_a, **_k: {"required": False},
    )
    monkeypatch.setattr(
        wsk_mod,
        "_inject_http_request_context",
        lambda payload, *_a, **_k: payload,
    )
    monkeypatch.setattr(wsk_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        wsk_mod,
        "_get_trusted_skill_pubkeys_map",
        AsyncMock(return_value={}),
    )
    monkeypatch.setattr(
        wsk_mod,
        "_signature_gate_eval",
        lambda **_k: {"required": False, "verified": False, "reason": "test"},
    )
    monkeypatch.setattr(wsk_mod, "_record_changeset", AsyncMock())
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )
    harness = MagicMock()
    harness.execute = AsyncMock(
        return_value=SimpleNamespace(run_id=rid, status="ok", payload={}, http_status=200)
    )
    monkeypatch.setattr(wsk_mod, "get_harness", lambda: harness)
    monkeypatch.setattr(
        wsk_mod,
        "wrap_execution_result_as_run_summary",
        lambda _r: {"run_id": rid, "status": "completed", "ok": True},
    )
    monkeypatch.setattr(wsk_mod, "_audit_execute", AsyncMock())

    http = SimpleNamespace(headers={})
    out = await wsk_mod.execute_workspace_skill(
        "ws_skill",
        _skill_req(session_id=sid),
        http,
        rt=None,
    )
    body = getattr(out, "body", None)
    if body is not None:
        import json

        content = json.loads(body.decode() if isinstance(body, (bytes, bytearray)) else body)
    else:
        content = out
    assert content.get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workspace.skills.execute"
        for e in (evs or [])
    )
