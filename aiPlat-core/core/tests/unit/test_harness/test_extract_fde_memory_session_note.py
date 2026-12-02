"""default-path：extraction confirm/reject/rebuild + canary/ingest/evolve + webhook + memory + confidence publish Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_extraction_confirm_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    eid = "extract_cfm_1"
    store.create_run(eid, eid, total_stages=1)

    from apps.fde.api import extraction_routes as er_mod
    from core.harness.execution.session_events import get_events

    class _Reg:
        async def execute(self, *_a, **_k):
            return {"status": "executed", "result": {"status": "confirmed"}}

    monkeypatch.setattr(
        "core.api.core_facade.get_action_registry", lambda: _Reg()
    )
    monkeypatch.setattr(er_mod, "resolve_request_role", lambda *_a, **_k: "admin")

    req = MagicMock()
    req.headers = {}
    out = await er_mod.confirm_extraction(req, eid, actor="a1")
    assert out.get("status") == "confirmed"
    evs = get_events(eid, run_id=eid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.extraction.confirm"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_extraction_reject_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    eid = "extract_rej_1"
    store.create_run(eid, eid, total_stages=1)

    from apps.fde.api import extraction_routes as er_mod
    from core.harness.execution.session_events import get_events

    class _Store:
        async def initialize(self):
            return None

        async def reject(self, _eid):
            return True

    monkeypatch.setattr(er_mod, "_store", _Store())

    out = await er_mod.reject_extraction(eid)
    assert out.get("status") == "rejected"
    evs = get_events(eid, run_id=eid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.extraction.reject"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_rebuild_facts_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "rebuild_dom_1"
    store.create_run(did, did, total_stages=1)

    from apps.fde.api import extraction_routes as er_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        er_mod,
        "fact_ledger_project_to_graph",
        AsyncMock(return_value={"ok": True, "domain_id": did}),
    )

    out = await er_mod.rebuild_facts_projection(
        tenant_id=did, domain_id=did, clear_projected=False
    )
    assert out.get("ok") is True
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.extraction.rebuild_facts"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_canary_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "canary_rb_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _Router:
        def check_auto_rollback(self, _spec):
            return "auto"

    monkeypatch.setattr(
        "core.api.core_facade.get_skill_router", lambda: _Router()
    )

    out = await fde_mod.canary_rollback(
        {"spec_id": sid, "session_id": sid, "reason": "test"}
    )
    assert out.get("status") == "rolled_back"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.canary.rollback"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_evolve_agent_network_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    aid = "agent_net_1"
    store.create_run(aid, aid, total_stages=1)

    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _Snap:
        def to_dict(self):
            return {"t": 1}

    class _Net:
        async def evolution_tracking(self, *_a, **_k):
            return [_Snap()]

    monkeypatch.setattr("core.api.core_facade.AgentNetwork", lambda: _Net())

    out = await fde_mod.evolve_agent_network(
        {"agent_ids": [aid], "session_id": aid}
    )
    assert out.get("snapshots")
    evs = get_events(aid, run_id=aid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.network.evolve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ingest_conversations_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ingest_conv_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _Res:
        def to_dict(self):
            return {"ok": True, "count": 1}

    class _Ing:
        async def ingest_recent(self, **_k):
            return _Res()

    monkeypatch.setattr("core.api.core_facade.ConversationIngestor", lambda: _Ing())

    out = await fde_mod.ingest_conversations({"session_id": sid, "hours": 2})
    assert out.get("ok") is True
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.knowledge.ingest_conversations"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_graph_webhook_ingest_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "webhook_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import action_routes as ar_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.ingest_abox_webhook",
        lambda *_a, **_k: {"status": "ok", "session_id": sid},
    )

    out = await ar_mod.graph_webhook_ingest(
        sid, {"session_id": sid, "entities": []}, x_aiplat_webhook_secret="s"
    )
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.graph.webhook_ingest"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_memory_capture_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "mem_cap_1"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import memory_import as mi_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.ingest_ide_capture",
        lambda **_k: {"ok": True, "session_id": sid},
    )

    out = await mi_mod.capture_ide_session(
        {"prompt": "p", "result": "r", "session_id": sid}, _auth="t"
    )
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.memory.capture"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_memory_sticky_upsert_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sticky_1"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import memory_import as mi_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.upsert_pinned_memory",
        lambda *_a, **_k: {"ok": True, "session_id": sid},
    )
    monkeypatch.setattr(mi_mod, "_tenant_from_request", lambda *_a, **_k: "t1")

    out = await mi_mod.upsert_sticky_memory(
        MagicMock(),
        {"content": "c", "key": "preference", "session_id": sid},
        _auth="t",
    )
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.memory.sticky_upsert"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_confidence_publish_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "calib_pub_1"
    store.create_run(cid, cid, total_stages=1)

    from apps.fde.api import confidence_calibration_routes as cc_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.publish_confidence_calibration",
        lambda **_k: {"status": "ok", "calibration_id": cid},
    )

    body = cc_mod.CalibrationPublishBody(
        domain="d1",
        query_type="q1",
        dataset_version="v1",
        sample_size=10,
        label_protocol="p",
        inter_annotator_agreement=0.9,
        weights={},
        calibration_version="cv1",
        ece=0.1,
        brier=0.2,
        high_precision=0.8,
        coverage=0.7,
        approved_by="a",
        valid_until="2099-01-01",
    )
    out = await cc_mod.publish_confidence_calibration_route(
        body=body, tenant_id="t1"
    )
    assert out.get("calibration_id") == cid
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.confidence.publish"
        for e in (evs or [])
    )
