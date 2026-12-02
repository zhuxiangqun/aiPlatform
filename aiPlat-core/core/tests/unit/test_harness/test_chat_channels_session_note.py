"""default-path：platform.chat.sessions.create Session note（kickoff 288 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_platform_chat_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "chat_sess_1"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import chat as ch
    from core.harness.execution.session_events import get_events

    class _Svc:
        async def create_session(self, *_a, **_k):
            return sid

    monkeypatch.setattr(ch, "_svc", lambda *_a, **_k: _Svc())
    out = await ch.create_session({"agent_id": "a1"}, rt=None, _auth="t")
    assert out.get("session_id") == sid
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.chat.sessions.create"
        for e in (evs or [])
    )
