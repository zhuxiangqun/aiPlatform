"""default-path：fde.object_types.draft Session note（kickoff 301 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_object_type_draft_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    otid = "OT_Demo"
    store.create_run(otid, otid, total_stages=1)

    from apps.fde.api import object_type_publish_routes as ot
    from apps.fde.api.object_type_publish_routes import ObjectTypeDraftBody
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.submit_object_type_draft",
        lambda **_k: {"status": "ok", "object_type_id": otid},
    )
    body = ObjectTypeDraftBody(
        object_type_id=otid,
        version="0.1.0",
        definition={"fields": []},
        actor="t",
        reason="test",
    )
    out = await ot.submit_object_type_draft_route(body=body, tenant_id="t1")
    assert out.get("status") == "ok"
    evs = get_events(otid, run_id=otid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.object_types.draft"
        for e in (evs or [])
    )
