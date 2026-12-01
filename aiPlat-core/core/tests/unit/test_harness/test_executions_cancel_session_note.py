"""default-path：executions.cancel 对 Pipeline run 写 pipeline_cancelled。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_cancel_execution_emits_pipeline_cancelled(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    pstore = prs.get_pipeline_run_store()
    sid = "sess_exec_cancel"
    eid = "run_exec_cancel"
    pstore.create_run(eid, sid, total_stages=1)

    from core.api.routers import executions_trace as et
    from core.harness.execution.session_events import get_events

    estore = MagicMock()
    estore.get_agent_execution = AsyncMock(
        return_value={
            "id": eid,
            "status": "running",
            "start_time": 1.0,
            "session_id": sid,
            "agent_id": "generic_agent",
            "metadata": {},
        }
    )
    estore.get_skill_execution = AsyncMock(return_value=None)
    estore.upsert_agent_execution = AsyncMock()
    monkeypatch.setattr(et, "_store", lambda _rt=None: estore)

    out = await et.cancel_execution(eid, body={"reason": "test"}, rt=None)
    assert out.get("status") == "cancelled"
    evs = get_events(sid, run_id=eid)
    assert any(getattr(e, "event_type", "") == "pipeline_cancelled" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "executions.cancel"
        for e in (evs or [])
    )
