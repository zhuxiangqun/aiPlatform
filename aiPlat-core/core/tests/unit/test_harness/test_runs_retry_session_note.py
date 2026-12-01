"""default-path：runs.retry 对 Pipeline 父 run 写 external_resume。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_runs_retry_notes_pipeline_parent(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    pstore = prs.get_pipeline_run_store()
    sid = "sess_runs_retry"
    rid = "run_runs_retry"
    pstore.create_run(rid, sid, total_stages=1)

    from core.api.routers import runs as runs_mod
    from core.harness.execution.session_events import get_events

    estore = MagicMock()
    estore.get_run_start_event = AsyncMock(
        return_value={
            "payload": {
                "kind": "agent",
                "agent_id": "generic_agent",
                "user_id": "u1",
                "session_id": sid,
                "request_payload": {},
            }
        }
    )
    monkeypatch.setattr(runs_mod, "_store", lambda _rt=None: estore)

    harness = MagicMock()
    harness.execute = AsyncMock(
        return_value=SimpleNamespace(
            run_id="run_new",
            status="completed",
            output={},
            error=None,
        )
    )
    monkeypatch.setattr(runs_mod, "get_harness", lambda: harness)
    monkeypatch.setattr(
        runs_mod,
        "wrap_execution_result_as_run_summary",
        lambda _r: {"status": "completed", "run_id": "run_new"},
    )
    monkeypatch.setattr(runs_mod, "mint_execute_session_id", lambda **_k: sid)
    monkeypatch.setattr(runs_mod, "new_prefixed_id", lambda _p: "run_new", raising=False)
    monkeypatch.setattr(
        "core.utils.ids.new_prefixed_id",
        lambda _p: "run_new",
    )

    http = SimpleNamespace()
    out = await runs_mod.retry_run(rid, http, rt=None)
    assert out.get("previous_run_id") == rid
    evs = get_events(sid, run_id=rid)
    assert any(getattr(e, "event_type", "") == "external_resume" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "runs.retry"
        for e in (evs or [])
    )
