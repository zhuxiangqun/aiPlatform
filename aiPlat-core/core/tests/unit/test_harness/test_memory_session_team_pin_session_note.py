"""default-path：memory session/team/pin/rules · knowledge collection update Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_memory_sessions_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "mem_sess_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import memory as mem
    from core.harness.execution.session_events import get_events

    class _MM:
        async def create_session(self, **_k):
            return SimpleNamespace(id=sid)

    monkeypatch.setattr(mem, "_store", lambda *_a, **_k: None)
    monkeypatch.setattr(mem, "_memory_mgr", lambda *_a, **_k: _MM())
    req = SimpleNamespace(session_id=None, metadata={})
    out = await mem.create_session(req, http_request=MagicMock(), rt=SimpleNamespace())
    assert out.get("session_id") == sid
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "memory.sessions.create"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_memory_team_brain_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "tb_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import memory as mem
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.publish_team_brain_manual",
        lambda **_k: {"id": sid},
    )
    monkeypatch.setattr(mem, "actor_from_http", lambda *_a, **_k: {})
    out = await mem.post_team_brain_solution(
        {"title": "t", "summary": "s"}, http_request=None
    )
    assert out.get("status") == "published"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "memory.team_brain.publish"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_memory_rules_update_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "memory.rules"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import memory as mem
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.harness.memory.manager.MemoryManager.save_memory_rules",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.harness.memory.manager.MemoryManager.load_memory_rules",
        lambda: {"ok": True},
    )
    out = await mem.update_memory_rules({"ignore_greetings": True})
    assert out.get("ok") is True
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "memory.rules.update"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_knowledge_collections_update_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "col_upd_1"
    store.create_run(cid, cid, total_stages=1)

    from core.api.routers import knowledge as kn
    from core.harness.execution.session_events import get_events

    class _KM:
        async def update_collection(self, *_a, **_k):
            return object()

    monkeypatch.setattr(kn, "_km", lambda *_a, **_k: _KM())
    out = await kn.update_collection(cid, {}, rt=SimpleNamespace())
    assert out.get("status") == "updated"
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "knowledge.collections.update"
        for e in (evs or [])
    )
