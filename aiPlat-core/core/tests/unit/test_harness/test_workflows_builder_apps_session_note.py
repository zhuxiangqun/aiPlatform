"""default-path：workflows.create Session note（kickoff 291 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_workflows_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    wid = "wf_create_1"
    store.create_run(wid, wid, total_stages=1)

    from api.routers import workflows as wf
    from core.harness.execution.session_events import get_events

    class _Svc:
        async def create(self, *_a, **_k):
            return {"id": wid, "name": "n1"}

    monkeypatch.setattr(wf, "_svc", _Svc())

    async def _noop(*_a, **_k):
        return None

    monkeypatch.setattr(wf, "_record_workflow_changeset", _noop)
    out = await wf.create_workflow_endpoint({"name": "n1"}, _auth="t")
    assert out.get("id") == wid
    evs = get_events(wid, run_id=wid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workflows.create"
        for e in (evs or [])
    )
