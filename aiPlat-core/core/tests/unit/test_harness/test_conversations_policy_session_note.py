"""default-path：platform.conversations.create Session note（kickoff 289 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_platform_conversations_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "convo_sess_1"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import conversations as cv
    from core.harness.execution.session_events import get_events

    class _Svc:
        async def create_conversation_session(self, *_a, **_k):
            return {"session_id": sid, "title": "t"}

    monkeypatch.setattr(cv, "_svc", lambda *_a, **_k: _Svc())
    monkeypatch.setattr(
        cv,
        "actor_from_http",
        lambda *_a, **_k: {"tenant_id": "t1", "actor_id": "u1"},
    )

    class _Req:
        tenant_id = None
        user_id = None
        title = "资料对话"
        scope = None
        profile = None
        agent_type = "materials_chat"

        def model_dump(self):
            return {}

    out = await cv.create_conversation(request=_Req(), http_request=object(), rt=None)
    assert out.get("session_id") == sid
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.conversations.create"
        for e in (evs or [])
    )
