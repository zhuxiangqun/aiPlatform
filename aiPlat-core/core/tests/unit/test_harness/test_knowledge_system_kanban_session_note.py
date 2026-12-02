"""default-path：knowledge reindex · system heal · kanban create · learning compile Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_knowledge_reindex_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "col_reindex_1"
    store.create_run(cid, cid, total_stages=1)

    from core.api.routers import knowledge as kn
    from core.harness.execution.session_events import get_events

    class _KM:
        async def reindex_collection(self, *_a, **_k):
            return True

        async def list_documents(self, *_a, **_k):
            return [{"id": "d1"}, {"id": "d2"}]

    monkeypatch.setattr(kn, "_km", lambda *_a, **_k: _KM())
    monkeypatch.setattr(
        "core.api.core_facade.get_semantic_cache",
        lambda: SimpleNamespace(enabled=False),
    )
    out = await kn.reindex_collection(cid, rt=None)
    assert out.get("status") == "reindexed"
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "knowledge.collections.reindex"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_system_heal_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "system-heal"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import system as sys_mod
    from core.harness.execution.session_events import get_events

    class _Diag:
        def diagnose(self):
            return {"overall_health": "ok", "overall_confidence": 1.0}

    class _Heal:
        def auto_heal(self, *_a, **_k):
            return {"actions": []}

    monkeypatch.setattr(
        "core.apps.evaluation.system_diagnostician.SystemDiagnostician",
        _Diag,
    )
    monkeypatch.setattr(
        "core.apps.evaluation.system_diagnostician.SystemHealer",
        _Heal,
    )
    out = await sys_mod.system_heal()
    assert out.get("health") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "system.heal"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_kanban_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    tid = "task_1"
    store.create_run(tid, tid, total_stages=1)

    from core.api.routers import kanban as kb_mod
    from core.harness.execution.session_events import get_events

    class _Eng:
        def create_task(self, **_k):
            return tid

    monkeypatch.setattr("core.api.core_facade.KanbanEngine", lambda: _Eng())
    body = SimpleNamespace(
        profile_id="default",
        title="t",
        description="",
        priority="normal",
        depends_on=[],
    )
    out = await kb_mod.create_kanban_task(body)
    assert out.get("task_id") == tid
    evs = get_events(tid, run_id=tid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "kanban.tasks.create"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_learning_compile_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "ch_compile_1"
    store.create_run(cid, cid, total_stages=1)

    from core.api.routers import wiki_learning as wl
    from core.harness.execution.session_events import get_events

    ch = SimpleNamespace(chapter_id=cid)

    async def _compile(*_a, **_k):
        return "body text"

    monkeypatch.setattr(
        "core.apps.learning.learning_paths.get_builtin_paths",
        lambda: {"p1": [ch]},
    )
    monkeypatch.setattr(
        "core.apps.learning.learning_paths.compile_chapter_body",
        _compile,
    )
    out = await wl.compile_chapter_body_endpoint(cid)
    assert out.get("status") == "compiled"
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.learning.chapter.compile"
        for e in (evs or [])
    )
