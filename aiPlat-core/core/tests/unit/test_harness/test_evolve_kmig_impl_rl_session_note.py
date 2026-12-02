"""default-path：FDE evolve/kmig/implementer + RL train Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_fde_evolve_enqueue_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "prop_1"
    rid = "prop_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import fde_phase4 as p4_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.enqueue_fde_evolve_proposal",
        lambda **_k: {"queued": True, "proposal_id": rid, "status": "queued"},
    )

    req = p4_mod.EvolveProposalRequest(keys=["k1"], domain_id="d1")
    out = await p4_mod.enqueue_evolve(req)
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.evolve.enqueue"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_fde_evolve_apply_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "prop_apply"
    rid = "prop_apply"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import fde_phase4 as p4_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.apply_fde_evolve_proposal",
        lambda *_a, **_k: {"proposal_id": rid, "state": "observing"},
    )

    req = p4_mod.EvolveReviewRequest(actor="a1")
    out = await p4_mod.apply_evolve(rid, req)
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.evolve.apply"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_knowledge_migration_start_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "job_kmig_1"
    rid = "job_kmig_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import knowledge_migration_routes as km_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.start_knowledge_migration",
        lambda **_k: {"status": "ok", "job_id": rid},
    )

    body = km_mod.MigrationStartBody(domain="d1", job_id=rid)
    out = await km_mod.start_knowledge_migration_route(body=body, tenant_id="t1")
    assert out.get("job_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.knowledge_migration.start"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_implementer_semantics_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "suite_impl_1"
    rid = "suite_impl_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import implementer_semantics_routes as is_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.run_implementer_semantics_suite",
        AsyncMock(return_value={"ok": True, "suite_id": rid}),
    )

    out = await is_mod.run_implementer_semantics_route(work_dir=None)
    assert out.get("suite_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.implementer_semantics.run"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_finetune_rl_train_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_rl_train"
    rid = "rl_job_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.misc.api import finetune as ft_mod
    from core.harness.execution.session_events import get_events

    run = SimpleNamespace(
        status="completed",
        iterations=1,
        total_episodes=8,
        avg_reward=0.5,
        avg_loss=0.1,
        run_id=rid,
    )
    trainer = MagicMock()
    trainer.train = AsyncMock(return_value=run)
    monkeypatch.setattr(
        "core.api.core_facade.get_rl_trainer",
        lambda **_k: trainer,
    )

    out = await ft_mod.start_training(
        {"base_model": "m1", "session_id": sid, "num_iterations": 1}
    )
    assert out.get("status") == "completed"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "finetune.rl.train"
        for e in (evs or [])
    )
