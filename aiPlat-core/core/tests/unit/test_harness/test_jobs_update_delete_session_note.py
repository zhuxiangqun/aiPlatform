"""default-path：jobs.delete Session note（kickoff 313 夹具）。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_delete_job_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "job-del-313"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import jobs as jobs_mod
    from core.harness.execution.session_events import get_events

    exec_store = MagicMock()
    exec_store.delete_job = AsyncMock(return_value=True)
    monkeypatch.setattr(jobs_mod, "_store", lambda: exec_store)

    out = await jobs_mod.delete_job(sid)
    assert out.get("status") == "deleted"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "jobs.delete"
        for e in (evs or [])
    )
