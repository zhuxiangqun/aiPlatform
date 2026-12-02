"""default-path：extraction apply / ECE train / raw-fact reconcile Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_arbitration_apply_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_arb"
    rid = "ticket_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import extraction_routes as er_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.k2_apply_arbitration",
        lambda *_a, **_k: {"ok": True},
    )

    out = await er_mod.apply_arbitration_ticket(
        rid, {"session_id": sid, "actor": "a1"}
    )
    assert out.get("ok") is True
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.extraction.arbitration.apply"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ece_train_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "ece_run_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import confidence_calibration_routes as cc_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.compute_ece_from_samples",
        lambda *_a, **_k: {"run_id": rid, "ece": 0.1},
    )

    body = cc_mod.EceTrainBody(samples=[{"p": 0.9, "y": 1}], n_bins=5)
    out = await cc_mod.compute_ece_from_samples_route(body=body)
    assert out.get("run_id") == rid
    # note falls back to run_id as session when body has no session_id
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.confidence.ece_train"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_raw_fact_reconcile_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "rfi_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import raw_fact_index_reconcile_routes as rfi_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.reconcile_raw_fact_index_chain",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )

    body = rfi_mod.ReconcileBody(domain_id="d1")
    out = await rfi_mod.reconcile_raw_fact_index_route(body=body, tenant_id="t1")
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.raw_fact_index.reconcile"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ontology_proposal_apply_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "prop_ont_1"
    rid = "prop_ont_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import extraction_routes as er_mod
    from core.harness.execution.session_events import get_events

    class _Store:
        async def initialize(self):
            return None

        async def get_ontology_proposal(self, *_a, **_k):
            return {"domain_id": "d1", "id": rid}

    class _VStore:
        def __init__(self, *_a, **_k):
            pass

        async def apply_proposal(self, *_a, **_k):
            return {"ok": True, "version": 2}

    monkeypatch.setattr(
        "core.api.core_facade.ActionStore",
        lambda: _Store(),
    )
    monkeypatch.setattr(
        "core.api.core_facade.VersionedOntologyStore",
        _VStore,
    )

    out = await er_mod.apply_ontology_proposal(rid)
    assert out.get("status") == "applied"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.extraction.ontology.apply"
        for e in (evs or [])
    )
