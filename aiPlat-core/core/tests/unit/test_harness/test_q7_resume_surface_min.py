"""Q7-resume-surface-min：resume_session 返回子摘要/事件边。"""

from __future__ import annotations

import os

import pytest


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


def test_child_session_resume_view_surfaces_summary(tmp_path):
    _reset_store(tmp_path)
    from core.harness.execution.session_events import (
        child_session_resume_view,
        record_child_summary,
        spawn_child_session,
    )

    parent = "sess_q7_resume_view"
    edge = spawn_child_session(parent, shared_session=False, label="w")
    record_child_summary(parent, edge["child_session_id"], "child done")
    view = child_session_resume_view(parent)
    assert view["q7_gold_path_satisfied"] is True
    assert any(s.get("summary") == "child done" for s in view["child_summaries"])


@pytest.mark.asyncio
async def test_resume_session_attaches_q7_overlay(tmp_path, monkeypatch):
    _reset_store(tmp_path)
    from core.harness.execution.session_events import (
        record_child_summary,
        resume_session,
        spawn_child_session,
    )

    parent = "sess_q7_resume_attach"
    edge = spawn_child_session(parent, shared_session=False)
    record_child_summary(parent, edge["child_session_id"], "overlay-summary")

    class _Eng:
        async def resume_from_checkpoint(self, *_a, **_k):
            return {"stage": "ok"}

    monkeypatch.setattr(
        "core.api.core_facade.create_pipeline_engine",
        lambda config=None: _Eng(),
    )
    monkeypatch.setenv("AIPLAT_SESSION_LEASE_ALLOW_FILE", "1")
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)

    state = await resume_session(parent, acquire_writer=True)
    assert state.get("stage") == "ok"
    assert state.get("_q7_gold_path_satisfied") is True
    assert any(
        s.get("summary") == "overlay-summary" for s in (state.get("_child_summaries") or [])
    )
