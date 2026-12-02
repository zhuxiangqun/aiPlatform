"""default-path：delivery approve/observe + evolve evaluate/observe + domain publish + seed backup + distill + promote reject Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


@pytest.mark.asyncio
async def test_delivery_approve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "deliv_appr_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde_delivery_pipeline as dp_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.approve_fde_delivery_session",
        lambda *_a, **_k: {"status": "ok", "session_id": sid},
    )
    out = await dp_mod.approve_delivery_pipeline(sid, None)
    assert out.get("session_id") == sid or out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.delivery.approve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_evolve_observe_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "evolve_obs_1"
    store.create_run(pid, pid, total_stages=1)

    from apps.fde.api import fde_phase4 as p4_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.record_fde_evolve_observation",
        lambda *_a, **_k: {"review_status": "observing"},
    )
    req = p4_mod.EvolveObserveRequest(actor="a1", metric_name="quality_score", metric_value=0.9)
    out = await p4_mod.observe_evolve(pid, req)
    assert out.get("message") == "observed"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.evolve.observe"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_domain_publish_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "dom_pub_1"
    store.create_run(did, did, total_stages=1)

    from apps.ontology_editor.api import domain_crud as dc_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(dc_mod, "resolve_request_tenant", lambda *_a, **_k: "t1")
    monkeypatch.setattr(
        "core.api.core_facade.publish_ontology_domain",
        lambda *_a, **_k: {"status": "published", "domain_id": did},
    )
    out = await dc_mod.publish_domain(did, MagicMock())
    assert out.get("domain_id") == did or out.get("status") == "published"
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "ontology_editor.domain.publish"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_revision_restore_reject_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "rev_rej_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import revision_restore_routes as rr_mod
    from core.harness.execution.session_events import get_events

    async def _rej(**_k):
        return {"status": "rejected", "request_id": rid}

    monkeypatch.setattr(
        "core.api.core_facade.fact_ledger_reject_revision_restore", _rej
    )
    body = rr_mod.RestoreDecisionBody(actor="a1", reason="no")
    out = await rr_mod.reject_revision_restore_route(
        rid, body=body, tenant_id="t1"
    )
    assert out.get("status") == "rejected"
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.revision_restore.reject"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_seed_backup_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    bid = "seed_bak_1"
    store.create_run(bid, bid, total_stages=1)

    from apps.fde.api import object_type_publish_routes as ot_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.backup_knowledge_seed_authority_snapshot",
        lambda **_k: {"status": "ok", "backup_id": bid},
    )
    body = ot_mod.ObjectTypeSeedAuthorityBackupBody(tenant_id="t1")
    out = await ot_mod.backup_seed_authority_snapshot_route(body=body)
    assert out.get("backup_id") == bid
    evs = get_events(bid, run_id=bid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.object_types.seed_authority.backup"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_finetune_distill_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    jid = "distill_1"
    store.create_run(jid, jid, total_stages=1)

    from apps.misc.api import finetune as ft_mod
    from core.harness.execution.session_events import get_events

    class _Eng:
        async def distill(self, **_k):
            return jid

    monkeypatch.setattr(
        "core.api.core_facade.get_distillation_engine", lambda: _Eng()
    )
    out = await ft_mod.start_distillation({"session_id": jid, "teacher_model": "t"})
    assert out.get("job_id") == jid
    evs = get_events(jid, run_id=jid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "finetune.distill.start"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workbench_promote_reject_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "promo_rej_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.workbench.api import workbench as wb_mod
    from core.harness.execution.session_events import get_events

    class _SL:
        def promote_reject(self, *_a, **_k):
            return True

    monkeypatch.setattr(
        "core.api.core_facade.get_spec_lifecycle", lambda: _SL()
    )
    out = await wb_mod.reject_promotion(sid, {"session_id": sid, "reason": "x"})
    assert out.get("promotion_status") == "rejected"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "workbench.promote.reject"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_evo_execute_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "evox_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _Res:
        task = "t"
        atom_count = 2
        coverage_verified = True
        atoms_executed = 2
        atoms_failed = 0
        collected_count = 2
        total_correct_in_atoms = 2
        total_correct_in_final = 2
        loss_count = 0
        loss_rate = 0.0
        retention_rate = 1.0
        loss_root_causes = []
        summary = "ok"
        total_time_ms = 1

    class _Ex:
        def __init__(self, **_k):
            pass

        async def run(self, *_a, **_k):
            return _Res()

    monkeypatch.setattr("core.api.core_facade.EvoXExecutor", _Ex)
    out = await fde_mod.run_evox_swarm({"session_id": sid, "task": "t"})
    assert out.get("atom_count") == 2
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.evo.execute"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_kmig_attest_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    jid = "attest_1"
    store.create_run(jid, jid, total_stages=1)

    from apps.fde.api import knowledge_migration_routes as km_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.attest_knowledge_production_cutover_readiness",
        lambda *_a, **_k: {"status": "ok", "job_id": jid},
    )
    body = km_mod.ProductionAttestBody(actor="a1", reason="ready")
    out = await km_mod.attest_knowledge_production_cutover_route(
        jid, body=body, tenant_id="t1"
    )
    assert out.get("status") == "ok"
    evs = get_events(jid, run_id=jid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.knowledge_migration.production_attest"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_recording_start_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "rec_start_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _Rec:
        def start(self, description=""):
            return rid

    monkeypatch.setattr(
        "core.api.core_facade.OperationRecorder",
        SimpleNamespace(get=lambda: _Rec()),
    )
    out = await fde_mod.start_recording({"session_id": rid, "description": "d"})
    assert out.get("recording_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.recording.start"
        for e in (evs or [])
    )
