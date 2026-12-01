"""default-path：finetune.cancel / finetune.train 登记 note_external_resume。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_finetune_cancel_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_ft_cancel"
    rid = "run_ft_cancel"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import finetune as ft_mod
    from core.harness.execution.session_events import get_events

    mgr = MagicMock()
    mgr.cancel = MagicMock(return_value=True)
    monkeypatch.setattr(ft_mod, "_get_job_mgr", lambda: mgr)
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await ft_mod.cancel_job("ft_job_1")
    assert out.get("status") == "cancelled"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "finetune.cancel"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_finetune_train_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_ft_train"
    rid = "run_ft_train"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import finetune as ft_mod
    from core.harness.execution.session_events import get_events

    run = SimpleNamespace(
        status="completed",
        iterations=1,
        total_episodes=8,
        avg_reward=0.5,
        avg_loss=0.1,
    )
    trainer = MagicMock()
    trainer.train = AsyncMock(return_value=run)
    monkeypatch.setattr(
        "core.api.core_facade.get_rl_trainer",
        lambda **_k: trainer,
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await ft_mod.start_training(
        {"base_model": "m1", "dataset_id": "ds1", "session_id": sid}
    )
    assert out.get("status") == "completed"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "finetune.train"
        for e in (evs or [])
    )
