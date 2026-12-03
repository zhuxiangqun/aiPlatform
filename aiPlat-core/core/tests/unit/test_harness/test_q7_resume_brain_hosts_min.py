"""Q7：resume_session 附带 _brain_hosts（dual-brain 可观测）。"""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock

import pytest


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


@pytest.mark.asyncio
async def test_resume_session_includes_brain_hosts(tmp_path, monkeypatch):
    store = _reset_store(tmp_path)
    from core.harness.execution.session_events import (
        record_child_summary,
        resume_session,
        spawn_child_session,
    )

    parent = "sess_q7_resume_hosts"
    monkeypatch.setenv("AIPLAT_HOST_ID", "brain-x")
    child = spawn_child_session(parent, label="w")
    record_child_summary(parent, str(child["child_session_id"]), "done")

    # stub engine resume（本切片只验 edges/hosts 附着）
    engine = MagicMock()
    engine.resume_from_checkpoint = AsyncMock(return_value={"ok": True})
    monkeypatch.setattr(
        "core.api.core_facade.create_pipeline_engine",
        lambda **_k: engine,
    )
    monkeypatch.setattr(
        "core.harness.execution.session_lease.acquire_session_writer",
        lambda *a, **k: {"worker_id": "w1"},
    )
    monkeypatch.setattr(
        "core.harness.execution.session_lease.renew_session_writer",
        lambda *a, **k: True,
    )
    monkeypatch.setattr(
        "core.harness.execution.session_lease.release_session_writer",
        lambda *a, **k: True,
    )
    monkeypatch.setattr(
        "core.harness.execution.session_lease.session_writer_holder",
        lambda *a, **k: None,
    )

    # ensure parent has a run (spawn already created)
    assert store.get_run_by_project(parent)
    out = await resume_session(parent, acquire_writer=True)
    assert out.get("_q7_gold_path_satisfied") is True
    assert "brain-x" in (out.get("_brain_hosts") or [])
    assert out.get("_child_summaries")
