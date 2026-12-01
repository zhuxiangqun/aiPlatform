"""default-path：pipeline_failed Session 写入（HTTP 失败路径 / orphan）。"""

from __future__ import annotations

import asyncio


def test_emit_pipeline_session_helper(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_fail_helper"
    rid = "run_fail_helper"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers.pipeline_execution import _emit_pipeline_session
    from core.harness.execution.session_events import get_events

    _emit_pipeline_session(
        session_id=sid,
        run_id=rid,
        event_type="pipeline_failed",
        payload={"action": "execute_failed", "source": "pipeline.run"},
    )
    evs = get_events(sid, run_id=rid)
    assert any(getattr(e, "event_type", "") == "pipeline_failed" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("action") == "execute_failed"
        for e in (evs or [])
    )


def test_orphan_cleanup_emits_pipeline_failed(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_orphan_fail"
    rid = "run_orphan_fail"
    store.create_run(rid, sid, total_stages=1)
    store.update_run_phase(rid, "executing")

    from core.api.routers.pipeline_execution import cleanup_orphaned_pipelines
    from core.harness.execution.session_events import get_events

    asyncio.run(cleanup_orphaned_pipelines())
    run = store.get_run(rid) or {}
    assert run.get("phase") == "failed"
    evs = get_events(sid, run_id=rid)
    assert any(getattr(e, "event_type", "") == "pipeline_failed" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("action") == "orphan_cleanup"
        for e in (evs or [])
    )


def test_orphan_cleanup_emits_stale_paused_expired(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_stale_pause"
    rid_old = "run_stale_old"
    rid_new = "run_stale_new"
    store.create_run(rid_old, sid, total_stages=1)
    store.update_run_phase(rid_old, "paused")
    store.create_run(rid_new, sid, total_stages=1)
    store.update_run_phase(rid_new, "paused")

    from core.api.routers.pipeline_execution import cleanup_orphaned_pipelines
    from core.harness.execution.session_events import get_events

    # Force deterministic "latest" selection: keep rid_new, expire rid_old
    monkeypatch.setattr(
        store,
        "list_paused_runs",
        lambda: [
            {
                "run_id": rid_old,
                "project_id": sid,
                "updated_at": "2020-01-01T00:00:00",
                "current_stage_idx": 0,
                "tokens_budget": 1000,
            },
            {
                "run_id": rid_new,
                "project_id": sid,
                "updated_at": "2026-01-01T00:00:00",
                "current_stage_idx": 0,
                "tokens_budget": 1000,
            },
        ],
    )
    # Avoid heavy HITL rebuild for the latest paused run
    monkeypatch.setattr(
        "core.api.core_facade.create_pipeline_engine",
        lambda **_k: (_ for _ in ()).throw(RuntimeError("skip_rebuild")),
    )

    asyncio.run(cleanup_orphaned_pipelines())
    old = store.get_run(rid_old) or {}
    assert old.get("phase") == "expired"
    evs = get_events(sid, run_id=rid_old, include_non_progress=True)
    assert any(getattr(e, "event_type", "") == "pipeline_cancelled" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("action") == "stale_paused_expired"
        for e in (evs or [])
    )
