"""default-path：platform.channels.update Session note（kickoff 290 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_platform_channels_update_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "ch_upd_1"
    store.create_run(cid, cid, total_stages=1)

    from api.routers import channels as ch
    from core.harness.execution.session_events import get_events

    ch._channels[cid] = {"id": cid, "name": cid, "updated_at": 0.0}
    out = await ch.update_channel(cid, {"name": "n2"}, _auth="t")
    assert out.get("name") == "n2"
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.channels.update"
        for e in (evs or [])
    )
