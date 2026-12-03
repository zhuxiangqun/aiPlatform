"""default-path：credentials/variables delete Session note（kickoff 317 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_credentials_delete_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "cred-del-317"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import credentials as cred
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(cred, "_load", lambda: [{"id": sid, "name": "t"}])
    monkeypatch.setattr(cred, "_save", lambda _items: None)

    out = await cred.delete_credential(sid)
    assert out.get("status") == "deleted"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "credentials.delete"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_variables_delete_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "var-del-317"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import variables as var
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(var, "_load", lambda: [{"id": sid, "name": "t"}])
    monkeypatch.setattr(var, "_save", lambda _items: None)

    out = await var.delete_variable(sid)
    assert out.get("status") == "deleted"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "variables.delete"
        for e in (evs or [])
    )
