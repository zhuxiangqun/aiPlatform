"""default-path：grilling.start/finalize + pipelines.fork 登记 note_external_resume。"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest


@pytest.mark.asyncio
async def test_grilling_start_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_grill_start"
    rid = "run_grill_start"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import grilling as g_mod
    from core.api.routers.grilling import StartGrillRequest
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.start_grilling",
        lambda *_a, **_k: {"session_id": sid, "status": "started", "question": "q1"},
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await g_mod.start_grill(
        StartGrillRequest(entry_point="clarify", domain_id="d1")
    )
    assert out.get("session_id") == sid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "grilling.start"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_grilling_finalize_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_grill_fin"
    rid = "run_grill_fin"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import grilling as g_mod
    from core.api.routers.grilling import FinalizeRequest
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade._finalize_grilling",
        lambda *_a, **_k: {"session_id": sid, "status": "finalized"},
    )

    out = await g_mod.finalize_grill(FinalizeRequest(session_id=sid))
    assert out.get("status") == "finalized"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "grilling.finalize"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_pipeline_fork_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_fork"
    parent = "run_parent"
    child = "run_child"
    store.create_run(parent, sid, total_stages=1)

    from core.api.routers import pipeline_execution as pe_mod
    from core.harness.execution.session_events import get_events

    fake_store = MagicMock()
    fake_store.fork_run_from_events = MagicMock(return_value={"stage": 1})
    fake_store.get_run = MagicMock(return_value={"run_id": parent, "project_id": sid})
    monkeypatch.setattr(
        "core.api.core_facade.get_pipeline_run_store",
        lambda: fake_store,
    )

    out = await pe_mod.fork_pipeline_run(
        parent, {"new_run_id": child, "project_id": sid, "note": "branch"}
    )
    assert out.get("status") == "forked"
    assert out.get("run_id") == child
    # note uses new_run_id; create child run so get_events can find via project
    store.create_run(child, sid, total_stages=1)
    # re-emit already happened; events keyed by session+parent store run may use child run_id
    evs = get_events(sid, run_id=child, include_non_progress=True)
    if not any(
        (getattr(e, "payload", None) or {}).get("source") == "pipelines.fork"
        for e in (evs or [])
    ):
        # note_external_resume may attach to existing parent project run
        evs = get_events(sid, run_id=parent, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "pipelines.fork"
        for e in (evs or [])
    )
