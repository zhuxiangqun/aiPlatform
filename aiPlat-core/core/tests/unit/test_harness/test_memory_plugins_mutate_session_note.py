"""default-path：memory.sessions.delete Session note（kickoff 315 夹具）。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_memory_session_delete_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "mem-del-315"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import memory as mem_mod
    from core.harness.execution.session_events import get_events

    exec_store = MagicMock()
    exec_store.get_memory_session = AsyncMock(
        return_value={"session_id": sid, "tenant_id": ""}
    )
    exec_store.delete_memory_session = AsyncMock(return_value=True)
    monkeypatch.setattr(mem_mod, "_store", lambda _rt=None: exec_store)
    monkeypatch.setattr(
        mem_mod,
        "actor_from_http",
        lambda *_a, **_k: {"tenant_id": "", "actor_id": "t"},
    )

    req = MagicMock()
    out = await mem_mod.delete_session(sid, req, rt=MagicMock())
    assert out.get("status") == "deleted"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "memory.sessions.delete"
        for e in (evs or [])
    )
