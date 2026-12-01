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
