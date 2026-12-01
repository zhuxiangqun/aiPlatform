"""default-path：agents.stop 调用 note_external_resume。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_stop_agent_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_agent_stop"
    rid = "run_agent_stop"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import agents as agents_mod
    from core.harness.execution.session_events import get_events

    mgr = MagicMock()
    mgr.stop_agent = AsyncMock(return_value=True)
    monkeypatch.setattr(agents_mod, "_agent_mgr", lambda _rt=None: mgr)
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await agents_mod.stop_agent("generic_agent", rt=None)
    assert out.get("status") == "stopped"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(getattr(e, "event_type", "") == "external_resume" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "agents.stop"
        for e in (evs or [])
    )
