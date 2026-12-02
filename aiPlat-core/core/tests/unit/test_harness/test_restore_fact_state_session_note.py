"""default-path：revision-restore / fact-state transition / snapshot restore Session note。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_revision_restore_request_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "rev_req_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import revision_restore_routes as rr_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.fact_ledger_request_revision_restore",
        AsyncMock(return_value={"request_id": rid, "status": "pending"}),
    )

    body = rr_mod.RestoreRequestBody(
        entity_type="fact",
        entity_id="f1",
        target_revision=2,
        requester="u1",
        reason="rollback",
    )
    out = await rr_mod.request_revision_restore_route(body=body, tenant_id="t1")
    assert out.get("request_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.revision_restore.request"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_revision_restore_approve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "rev_appr_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import revision_restore_routes as rr_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.fact_ledger_approve_revision_restore",
        AsyncMock(return_value={"run_id": rid, "status": "approved"}),
    )

    body = rr_mod.RestoreDecisionBody(actor="a1", reason="ok")
    out = await rr_mod.approve_revision_restore_route(
        request_id=rid, body=body, tenant_id="t1"
    )
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.revision_restore.approve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_fact_review_transition_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    fid = "fact_1"
    store.create_run(fid, fid, total_stages=1)

    from apps.fde.api import fact_state_routes as fs_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.transition_fact_review",
        AsyncMock(return_value={"fact_id": fid, "to_status": "published"}),
    )

    body = fs_mod.FactTransitionBody(
        to_status="published", actor="a1", reason="ok", role="reviewer"
    )
    out = await fs_mod.transition_fact_review_route(
        fact_id=fid, body=body, tenant_id="t1"
    )
    assert out.get("fact_id") == fid
    evs = get_events(fid, run_id=fid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.fact_state.review_transition"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_fact_lifecycle_transition_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    fid = "fact_life_1"
    store.create_run(fid, fid, total_stages=1)

    from apps.fde.api import fact_state_routes as fs_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.transition_fact_lifecycle",
        AsyncMock(return_value={"fact_id": fid, "to_status": "active"}),
    )

    body = fs_mod.FactTransitionBody(to_status="active", actor="a1", reason="ok")
    out = await fs_mod.transition_fact_lifecycle_route(
        fact_id=fid, body=body, tenant_id="t1"
    )
    assert out.get("fact_id") == fid
    evs = get_events(fid, run_id=fid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.fact_state.lifecycle_transition"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_claim_transition_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "claim_1"
    store.create_run(cid, cid, total_stages=1)

    from apps.fde.api import fact_state_routes as fs_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.transition_claim_status",
        AsyncMock(return_value={"claim_id": cid, "to_status": "accepted"}),
    )

    body = fs_mod.ClaimTransitionBody(
        to_status="accepted", actor="a1", reason="ok"
    )
    out = await fs_mod.transition_claim_status_route(
        claim_id=cid, body=body, tenant_id="t1"
    )
    assert out.get("claim_id") == cid
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.fact_state.claim_transition"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_snapshot_restore_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_snap_1"
    snap = "snap_1"
    store.create_run(snap, sid, total_stages=1)

    from api.routers import execution_snapshots as es_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        es_mod,
        "rbac_guard",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        es_mod.core_facade,
        "restore_execution_snapshot",
        lambda *_a, **_k: {"ok": True, "session_id": sid},
    )

    http = MagicMock()
    out = await es_mod.restore_snapshot(sid, snap, http)
    assert out.get("ok") is True
    evs = get_events(sid, run_id=snap, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.execution_snapshots.restore"
        for e in (evs or [])
    )
