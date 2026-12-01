"""default-path：finetune.distill/scratch + jobs.dlq.retry 登记 note_external_resume。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_finetune_distill_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_ft_distill"
    rid = "distill_job_1"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import finetune as ft_mod
    from core.harness.execution.session_events import get_events

    engine = MagicMock()
    engine.distill = AsyncMock(return_value=rid)
    monkeypatch.setattr(
        "core.api.core_facade.get_distillation_engine",
        lambda: engine,
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await ft_mod.start_distillation(
        {"teacher_model": "t", "student_model": "s", "session_id": sid}
    )
    assert out.get("job_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "finetune.distill"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_finetune_scratch_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_ft_scratch"
    rid = "scratch_job_1"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import finetune as ft_mod
    from core.harness.execution.session_events import get_events

    engine = MagicMock()
    engine.train_from_scratch = AsyncMock(return_value=rid)
    monkeypatch.setattr(
        "core.api.core_facade.get_full_training_engine",
        lambda: engine,
    )
    monkeypatch.setattr(
        "core.api.core_facade.FullTrainingConfig",
        lambda **kw: SimpleNamespace(**kw),
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await ft_mod.start_scratch_training(
        {"dataset_id": "ds1", "session_id": sid}
    )
    assert out.get("job_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "finetune.scratch"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_jobs_dlq_retry_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_dlq_retry"
    rid = "dlq_run_1"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import jobs as jobs_mod
    from core.harness.execution.session_events import get_events

    scheduler = MagicMock()
    scheduler.retry_dlq_delivery = AsyncMock(
        return_value={"id": rid, "ok": True, "session_id": sid}
    )
    monkeypatch.setattr(jobs_mod, "_scheduler", lambda: scheduler)
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await jobs_mod.retry_job_delivery_dlq("dlq_1")
    assert out.get("id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "jobs.dlq.retry"
        for e in (evs or [])
    )
