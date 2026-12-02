"""default-path：builder.projects.create Session note（kickoff 292 夹具）。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest


@pytest.mark.asyncio
async def test_builder_projects_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "prj_note_1"
    store.create_run(pid, pid, total_stages=1)

    from api.routers import builder as bd
    from core.harness.execution.session_events import get_events

    class _Svc:
        async def create_project(self, *_a, **_k):
            return SimpleNamespace(project_id=pid, model_dump=lambda: {"project_id": pid})

    monkeypatch.setattr(bd, "_get_svc", lambda: _Svc())
    out = await bd.create_project(req=SimpleNamespace(), _auth="t")
    assert out.get("project_id") == pid
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.projects.create"
        for e in (evs or [])
    )
