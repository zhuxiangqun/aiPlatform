"""default-path：org.goals.status Session note（kickoff 294 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_org_goals_status_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    gid = "goal_status_1"
    store.create_run(gid, gid, total_stages=1)

    from apps.org.api import routes as org
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.org_set_goal_status",
        lambda *_a, **_k: {"status": "ok", "goal_id": gid},
    )
    out = await org.org_goal_status(gid, {"status": "active"})
    assert out.get("status") == "ok"
    evs = get_events(gid, run_id=gid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "org.goals.status"
        for e in (evs or [])
    )
