"""default-path：project cancel / hitl-resolve(db) 写 Session。"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest


@pytest.mark.asyncio
async def test_pipeline_cancel_emits_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_proj_cancel"
    rid = "run_proj_cancel"
    store.create_run(rid, sid, total_stages=1)
    store.update_run_phase(rid, "executing")

    from core.api.routers import pipeline_execution as pe
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(pe, "get_pipeline_run_store", lambda: store)

    out = await pe.pipeline_cancel(sid)
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=rid)
    assert any(getattr(e, "event_type", "") == "pipeline_cancelled" for e in (evs or []))


@pytest.mark.asyncio
async def test_hitl_resolve_db_emits_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_hitl_db"
    rid = "run_hitl_db"
    store.create_run(rid, sid, total_stages=1)
    store.update_run_phase(rid, "paused")

    from core.api.routers import pipeline_execution as pe
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(pe, "get_pipeline_run_store", lambda: store)
    monkeypatch.setattr(
        "core.api.core_facade.get_running_pipeline",
        lambda _pid: None,
    )

    req = MagicMock()
    req.json = MagicMock(return_value={"action": "approve", "feedback": "ok"})
    # request.json is async in FastAPI
    async def _json():
        return {"action": "approve", "feedback": "ok"}

    req.json = _json

    out = await pe.pipeline_hitl_resolve(sid, req)
    assert out.get("status") == "resolved"
    assert out.get("via") == "db"
    evs = get_events(sid, run_id=rid)
    assert any(getattr(e, "event_type", "") == "pipeline_hitl" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("action") == "hitl_approve"
        for e in (evs or [])
    )
