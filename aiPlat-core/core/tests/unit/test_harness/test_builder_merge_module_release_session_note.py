"""default-path：builder.projects.merge_apply Session note（kickoff 297 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_builder_merge_apply_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "proj_merge_1"
    store.create_run(pid, pid, total_stages=1)

    from api.routers import builder as bd
    from core.harness.execution.session_events import get_events

    class _Svc:
        async def merge_apply(self, *_a, **_k):
            return {"ok": True, "project_id": pid}

    monkeypatch.setattr(bd, "_get_svc", lambda: _Svc())
    out = await bd.project_merge_apply(pid, {"decisions": {}}, _auth="t")
    assert out.get("ok") is True
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.projects.merge_apply"
        for e in (evs or [])
    )
