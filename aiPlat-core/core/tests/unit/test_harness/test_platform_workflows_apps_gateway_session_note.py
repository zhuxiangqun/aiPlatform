"""default-path：workflows/apps/builder/gateway Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_workflows_execute_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "proj_wf_exec"
    rid = "proj_wf_exec"
    store.create_run(rid, sid, total_stages=1)

    from api.routers import workflows as wf_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        wf_mod,
        "_svc",
        SimpleNamespace(
            execute=AsyncMock(
                return_value={
                    "project_id": rid,
                    "workflow_id": "wf1",
                    "run_id": rid,
                }
            )
        ),
    )

    out = await wf_mod.execute_workflow_endpoint(
        "wf1", {"session_id": sid, "name": "n1"}, _auth="t"
    )
    assert out.get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workflows.execute"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workflows_stop_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "proj_wf_stop"
    rid = "proj_wf_stop"
    store.create_run(rid, sid, total_stages=1)

    from api.routers import workflows as wf_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.cancel_pipeline",
        lambda *_a, **_k: None,
    )

    out = await wf_mod.stop_workflow_run(
        "wf1", {"project_id": rid, "session_id": sid}, _auth="t"
    )
    assert out.get("status") == "cancelled"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workflows.stop"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_apps_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_apps_run"
    rid = "run_apps_1"
    store.create_run(rid, sid, total_stages=1)

    from api.routers import apps as apps_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        apps_mod,
        "_svc",
        SimpleNamespace(
            run_api=AsyncMock(
                return_value={"run_id": rid, "app_id": "a1", "mode": "api"}
            )
        ),
    )

    out = await apps_mod.run_api(
        "a1", {"session_id": sid, "input": "hi"}, _auth="t"
    )
    assert out.get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "apps.run"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_builder_session_start_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "builder_sess_1"
    rid = "builder_sess_1"
    store.create_run(rid, sid, total_stages=1)

    from api.routers import builder as b_mod
    from core.harness.execution.session_events import get_events

    svc = MagicMock()
    svc.start_pipeline = AsyncMock(
        return_value={"status": "ok", "run_id": rid, "project_id": sid}
    )
    monkeypatch.setattr(b_mod, "_get_svc", lambda: svc)

    resp = await b_mod.session_start(sid, _auth="t")
    assert resp is not None
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "builder.sessions.start"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_gateway_dlq_retry_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_gw_dlq"
    rid = "run_gw_dlq"
    store.create_run(rid, sid, total_stages=1)

    from api.routers import gateway as gw_mod
    from core.harness.execution.session_events import get_events

    item = {
        "status": "pending",
        "connector": "gateway",
        "url": "http://example.invalid/hook",
        "payload": {},
        "run_id": rid,
        "session_id": sid,
        "tenant_id": "t1",
    }
    estore = MagicMock()
    estore.get_connector_delivery_dlq_item = AsyncMock(return_value=item)
    estore.resolve_connector_delivery_dlq_item = AsyncMock(return_value=None)
    monkeypatch.setattr(gw_mod, "_store", lambda _rt: estore)
    monkeypatch.setattr(gw_mod, "require_gateway_admin", lambda *_a, **_k: None)

    class _CD:
        def __init__(self, **_k):
            pass

        async def post_webhook(self, **_k):
            return {"ok": True}

    monkeypatch.setattr(
        "core.api.services.ConnectorDelivery",
        _CD,
    )

    http = MagicMock()
    out = await gw_mod.retry_gateway_delivery_dlq(http, "dlq1", rt=None)
    assert out.get("ok") is True
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "gateway.dlq.retry"
        for e in (evs or [])
    )
