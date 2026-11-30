"""Phase E2: session writer lease — no dual live writers."""

from __future__ import annotations

import os
import time

import pytest


def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    # reset lease dir via env only


def test_acquire_release_and_conflict(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    from core.harness.execution.session_lease import (
        SessionWriterConflict,
        acquire_session_writer,
        release_session_writer,
        session_writer_holder,
    )

    a = acquire_session_writer("sess_e2", worker_id="w1", ttl_s=30)
    assert a["worker_id"] == "w1"
    assert session_writer_holder("sess_e2")["worker_id"] == "w1"

    with pytest.raises(SessionWriterConflict):
        acquire_session_writer("sess_e2", worker_id="w2", ttl_s=30)

    assert release_session_writer("sess_e2", worker_id="w1") is True
    assert session_writer_holder("sess_e2") is None
    b = acquire_session_writer("sess_e2", worker_id="w2", ttl_s=30)
    assert b["worker_id"] == "w2"
    release_session_writer("sess_e2", worker_id="w2")


def test_expired_lease_can_be_stolen(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    from core.harness.execution.session_lease import (
        acquire_session_writer,
        release_session_writer,
    )

    acquire_session_writer("sess_exp", worker_id="old", ttl_s=5)
    # Force expiry by rewriting expires_at
    from core.harness.execution import session_lease as sl

    path = sl._lease_path("sess_exp")
    data = sl._read(path)
    assert data
    data["expires_at"] = time.time() - 1
    sl._write(path, data)

    stolen = acquire_session_writer("sess_exp", worker_id="new", ttl_s=30)
    assert stolen["worker_id"] == "new"
    release_session_writer("sess_exp", worker_id="new")


@pytest.mark.asyncio
async def test_resume_session_blocks_second_writer(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    store.create_run("run_e2", "sess_resume_e2", total_stages=1)

    from core.harness.execution.session_lease import (
        SessionWriterConflict,
        acquire_session_writer,
        release_session_writer,
    )
    from core.harness.execution import session_events as se
    from unittest.mock import AsyncMock

    # Hold lease as w1
    acquire_session_writer("sess_resume_e2", worker_id="w1", ttl_s=60)

    monkeypatch.setattr(
        se,
        "create_pipeline_engine",
        lambda config=None: type("E", (), {"resume_from_checkpoint": AsyncMock(return_value={})})(),
        raising=False,
    )
    # Patch where resume imports it
    import core.api.core_facade as facade

    monkeypatch.setattr(
        facade,
        "create_pipeline_engine",
        lambda config=None: type(
            "E",
            (),
            {"resume_from_checkpoint": AsyncMock(return_value={"ok": True})},
        )(),
    )

    with pytest.raises(SessionWriterConflict):
        await se.resume_session("sess_resume_e2", worker_id="w2")

    release_session_writer("sess_resume_e2", worker_id="w1")
    out = await se.resume_session("sess_resume_e2", worker_id="w2")
    assert out.get("ok") is True
