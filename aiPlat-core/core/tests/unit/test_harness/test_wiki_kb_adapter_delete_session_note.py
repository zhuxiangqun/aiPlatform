"""default-path：adapters.delete Session note（kickoff 316 夹具）。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_adapters_delete_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "adp-del-316"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import adapters as adp
    from core.harness.execution.session_events import get_events

    am = MagicMock()
    am.delete_adapter = AsyncMock(return_value=True)
    monkeypatch.setattr(adp, "_am", lambda _rt=None: am)
    monkeypatch.setattr(
        adp,
        "_record_changeset",
        AsyncMock(return_value=None),
    )

    out = await adp.delete_adapter(sid, rt=MagicMock())
    assert out.get("status") == "deleted"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "adapters.delete"
        for e in (evs or [])
    )
