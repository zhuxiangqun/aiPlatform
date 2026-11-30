"""Phase B: Session 事件门面 — emit / get_events / resume_session。"""

from __future__ import annotations

import os
from types import SimpleNamespace
from typing import Any, Dict
from unittest.mock import AsyncMock

import pytest


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


def test_emit_and_get_events_slice(tmp_path):
    store = _reset_store(tmp_path)
    store.create_run("run_b1", "sess_b1", total_stages=2)

    from core.harness.execution.session_events import (
        PROGRESS_WRITE_CHECKLIST,
        emit_session_event,
        get_events,
        is_progress_event,
    )

    assert is_progress_event("pipeline_progress") is True
    assert is_progress_event("noise", non_progress=True) is False
    assert "must_via_facade" in PROGRESS_WRITE_CHECKLIST

    emit_session_event(
        session_id="sess_b1",
        run_id="run_b1",
        event_type="pipeline_progress",
        stage_id="0",
        payload={"phase": "executing", "current_stage_idx": 0},
    )
    emit_session_event(
        session_id="sess_b1",
        run_id="run_b1",
        event_type="pipeline_hitl",
        stage_id="1",
        payload={"phase": "review"},
    )
    emit_session_event(
        session_id="sess_b1",
        run_id="run_b1",
        event_type="custom_metric",
        payload={"n": 1},
        non_progress=True,
    )

    all_ev = get_events("sess_b1", offset=0, limit=10)
    assert len(all_ev) >= 3
    assert all_ev[0].event_type == "pipeline_progress"
    assert all_ev[0].payload.get("emitted_via") == "session_events"

    sliced = get_events("sess_b1", offset=1, limit=1)
    assert len(sliced) == 1
    assert sliced[0].event_type == "pipeline_hitl"

    prog_only = get_events("sess_b1", include_non_progress=False)
    assert all(not e.non_progress for e in prog_only)


def test_store_callback_uses_emit_facade(tmp_path):
    store = _reset_store(tmp_path)
    store.create_run("run_cb", "sess_cb", total_stages=1)
    from core.api.routers.pipeline_execution import _make_store_callback

    cb = _make_store_callback("run_cb", store)
    cb(
        {
            "session_id": "sess_cb",
            "phase": "executing",
            "_current_stage_idx": 0,
            "pass_rate": 0.1,
        }
    )
    evs = store.list_run_events("run_cb")
    assert any(e["event_type"] == "pipeline_progress" for e in evs)
    assert any(
        (e.get("payload") or {}).get("emitted_via") == "session_events" for e in evs
    )


@pytest.mark.asyncio
async def test_resume_session_delegates_to_engine(tmp_path, monkeypatch):
    store = _reset_store(tmp_path)
    store.create_run("run_rs", "sess_rs", total_stages=2)
    store.upsert_stage("run_rs", "s0", stage_idx=0, status="completed")
    store.upsert_stage("run_rs", "s1", stage_idx=1, status="failed", error_message="x")
    store.update_run_phase("run_rs", "failed", error="x")

    from core.harness.execution import session_events as se

    class _Eng:
        async def resume_from_checkpoint(self, run_id: str, session_id: str = ""):
            return {
                "session_id": session_id,
                "_run_id": run_id,
                "_resumed_via": "b4",
                "phase": "done",
            }

    monkeypatch.setattr(
        "core.api.core_facade.create_pipeline_engine",
        lambda config=None: _Eng(),
    )

    out = await se.resume_session("sess_rs", run_id="run_rs", config={})
    assert out.get("_resumed_via") == "b4"
    assert out.get("session_id") == "sess_rs"
