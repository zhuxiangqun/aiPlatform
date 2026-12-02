"""default-path：builder.teams.run Session note（kickoff 293 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_builder_teams_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    tid = "team_run_1"
    store.create_run(tid, tid, total_stages=1)

    from api.routers import builder as bd
    from core.harness.execution.session_events import get_events

    class _TeamSvc:
        async def run_team(self, *_a, **_k):
            return {"run_id": tid, "status": "started"}

    monkeypatch.setattr(bd, "_team_get_svc", lambda: _TeamSvc())
    out = await bd.run_team(tid, {"description": "d"}, _auth="t")
    assert out.get("run_id") == tid
    evs = get_events(tid, run_id=tid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "builder.teams.run"
        for e in (evs or [])
    )
