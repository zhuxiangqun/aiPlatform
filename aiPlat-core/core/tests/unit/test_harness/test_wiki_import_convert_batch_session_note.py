"""default-path：wiki.batch_atomize / seed / active_synthesis Session note（kickoff 320 夹具）。"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_batch_atomize_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "batch-atom-320"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.search_pages",
        lambda **_k: [],
    )
    monkeypatch.setattr(
        "core.api.core_facade.read_page",
        lambda *_a, **_k: None,
    )
    out = await wiki_mod.batch_atomize_endpoint(limit=1, category="topics", collection=sid)
    assert out.get("status") == "completed"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.batch_atomize"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_active_synthesis_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "active-syn-320"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    async def _fake(**_k):
        return {"gaps": 0}

    monkeypatch.setattr(
        "core.apps.evaluation.active_synthesis.run_active_synthesis",
        _fake,
    )
    out = await wiki_mod.run_active_synthesis(domain=sid, collection=sid, max_gaps=1)
    assert out.get("status") == "completed"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.active_synthesis"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_seed_instances_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "seed-inst-320"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.harness.knowledge.wiki_engine.seed_instances",
        AsyncMock(return_value={"atoms_created": 1, "contradictions_created": 0, "details": []}),
    )
    out = await wiki_mod.seed_instances_endpoint(collection=sid)
    assert out.get("status") == "completed"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.seed_instances"
        for e in (evs or [])
    )
