"""default-path：agents.start / execute 登记 note_external_resume。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_start_agent_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_agent_start"
    rid = "run_agent_start"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import agents as agents_mod
    from core.harness.execution.session_events import get_events

    mgr = MagicMock()
    mgr.start_agent = AsyncMock(return_value=True)
    monkeypatch.setattr(agents_mod, "_agent_mgr", lambda _rt=None: mgr)
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await agents_mod.start_agent("generic_agent", rt=None)
    assert out.get("status") == "started"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "agents.start"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_execute_agent_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_agent_exec"
    rid = "run_agent_exec"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import agents as agents_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        agents_mod,
        "_inject_http_request_context",
        lambda payload, *_a, **_k: payload,
    )
    monkeypatch.setattr(agents_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )
    harness = MagicMock()
    harness.execute = AsyncMock(
        return_value=SimpleNamespace(run_id=rid, status="ok", payload={}, http_status=200)
    )
    monkeypatch.setattr(agents_mod, "get_harness", lambda: harness)
    monkeypatch.setattr(
        agents_mod,
        "wrap_execution_result_as_run_summary",
        lambda _r: {"run_id": rid, "status": "completed", "ok": True},
    )
    monkeypatch.setattr(
        agents_mod,
        "_audit_execute",
        AsyncMock(),
    )

    http = SimpleNamespace()
    out = await agents_mod.execute_agent(
        "generic_agent",
        {"message": "hi", "session_id": sid},
        http,
        rt=None,
    )
    # execute_agent returns JSONResponse
    body = getattr(out, "body", None)
    if body is not None:
        import json

        content = json.loads(body.decode() if isinstance(body, (bytes, bytearray)) else body)
    else:
        content = out
    assert content.get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "agents.execute"
        for e in (evs or [])
    )
