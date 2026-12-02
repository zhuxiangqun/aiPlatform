"""default-path：adapters create/update/test · credentials/variables update Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_adapters_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    aid = "adp_1"
    store.create_run(aid, aid, total_stages=1)

    from core.api.routers import adapters as ad
    from core.harness.execution.session_events import get_events

    class _AM:
        async def create_adapter(self, **_k):
            return SimpleNamespace(id=aid)

    monkeypatch.setattr(ad, "_am", lambda *_a, **_k: _AM())
    monkeypatch.setattr(ad, "_record_changeset", AsyncMock(return_value=None))
    req = SimpleNamespace(
        name="n",
        provider="p",
        api_key="k",
        api_base_url="",
        description="",
    )
    out = await ad.create_adapter(req, rt=SimpleNamespace())
    assert out.get("adapter_id") == aid
    evs = get_events(aid, run_id=aid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "adapters.create"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_adapters_test_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    aid = "adp_test_1"
    store.create_run(aid, aid, total_stages=1)

    from core.api.routers import adapters as ad
    from core.harness.execution.session_events import get_events

    class _AM:
        async def test_connection(self, *_a, **_k):
            return {"ok": True}

    monkeypatch.setattr(ad, "_am", lambda *_a, **_k: _AM())
    out = await ad.test_adapter(aid, {}, rt=SimpleNamespace())
    assert out.get("ok") is True
    evs = get_events(aid, run_id=aid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "adapters.test"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_variables_update_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    vid = "var_upd_1"
    store.create_run(vid, vid, total_stages=1)

    from core.api.routers import variables as var_mod
    from core.harness.execution.session_events import get_events

    items = [
        {
            "id": vid,
            "name": "n",
            "value": "v",
            "scope": "global",
            "description": "",
            "updated_at": "",
        }
    ]
    monkeypatch.setattr(var_mod, "_load", lambda: items)
    monkeypatch.setattr(var_mod, "_save", lambda *_a, **_k: None)
    body = SimpleNamespace(name="n2", value=None, scope=None, description=None)
    out = await var_mod.update_variable(vid, body)
    assert out.get("name") == "n2"
    evs = get_events(vid, run_id=vid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "variables.update"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_jobs_enable_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    jid = "job_en_1"
    store.create_run(jid, jid, total_stages=1)

    from core.api.routers import jobs as jobs_mod
    from core.harness.execution.session_events import get_events

    class _Store:
        async def get_job(self, *_a, **_k):
            return {"id": jid, "cron": "0 * * * *"}

        async def update_job(self, *_a, **_k):
            return {"id": jid, "enabled": True}

    monkeypatch.setattr(jobs_mod, "_store", lambda: _Store())
    monkeypatch.setattr(
        jobs_mod, "next_run_from_cron", lambda *_a, **_k: 1.0
    )
    out = await jobs_mod.enable_job(jid)
    assert out.get("enabled") is True
    evs = get_events(jid, run_id=jid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "jobs.enable"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_credentials_update_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "cred_upd_1"
    store.create_run(cid, cid, total_stages=1)

    from core.api.routers import credentials as cred
    from core.harness.execution.session_events import get_events

    items = [
        {
            "id": cid,
            "name": "n",
            "key": "secret",
            "provider": "p",
            "tool_name": "t",
            "updated_at": "",
        }
    ]
    monkeypatch.setattr(cred, "_load", lambda: items)
    monkeypatch.setattr(cred, "_save", lambda *_a, **_k: None)
    monkeypatch.setattr(cred, "_mask_item", lambda c: {**c, "key": "***"})
    body = SimpleNamespace(name="n2", key=None, provider=None, tool_name=None)
    out = await cred.update_credential(cid, body)
    assert out.get("name") == "n2"
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "credentials.update"
        for e in (evs or [])
    )
