"""default-path：runs.cancel 对 Pipeline run 写 pipeline_cancelled。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_runs_cancel_emits_pipeline_cancelled(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    pstore = prs.get_pipeline_run_store()
    sid = "sess_runs_cancel"
    rid = "run_runs_cancel"
    pstore.create_run(rid, sid, total_stages=1)

    from core.api.routers import runs as runs_mod
    from core.harness.execution.session_events import get_events

    estore = MagicMock()
    estore.get_run_summary = AsyncMock(
        return_value={"run_id": rid, "trace_id": None, "status": "running"}
    )
    estore.cancel_queued_run = AsyncMock(return_value=False)
    estore.append_run_event = AsyncMock()
    estore.has_run_end = AsyncMock(return_value=True)

    monkeypatch.setattr(runs_mod, "_store", lambda _rt=None: estore)
    monkeypatch.setattr(
        runs_mod,
        "actor_from_http",
        lambda *_a, **_k: {"tenant_id": "t1", "actor_id": "a1", "actor_role": "dev"},
    )

    http = SimpleNamespace()
    out = await runs_mod.cancel_run(rid, http, body={"reason": "test"}, rt=None)
    assert out.get("status") == "cancel_requested"
    evs = get_events(sid, run_id=rid)
    assert any(getattr(e, "event_type", "") == "pipeline_cancelled" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "runs.cancel"
        for e in (evs or [])
    )
