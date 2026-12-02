"""default-path：workspace hooks · markings · field-perm · models profile · mcp lifecycle Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_workspace_hooks_upsert_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    name = "hook_note_1"
    store.create_run(name, name, total_stages=1)

    from core.api.routers import workspace_hooks as wh
    from core.harness.execution.session_events import get_events

    out = await wh.upsert_workspace_hook(name, {"content": "def on_event(**k): pass\n"})
    assert out.get("status") == "saved"
    evs = get_events(name, run_id=name, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workspace.hooks.upsert"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_markings_set_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    uri = "ent://marking_1"
    store.create_run(uri, uri, total_stages=1)

    from core.api.routers import wiki_markings as wm
    from core.harness.execution.session_events import get_events

    class _M:
        def to_dict(self):
            return {"ok": True}

    monkeypatch.setattr(
        "core.harness.knowledge.knowledge_markings.set_marking",
        lambda **_k: _M(),
    )
    monkeypatch.setattr(
        "core.harness.knowledge.knowledge_markings.MarkingLevel",
        lambda x: x,
    )
    req = SimpleNamespace(
        entity_uri=uri, label="l1", level=2, scope="default"
    )
    out = await wm.set_entity_marking(req, collection="c1")
    assert out.get("status") == "ok"
    evs = get_events(uri, run_id=uri, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.markings.set"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_field_permissions_set_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    uri = "ent://field_1"
    store.create_run(uri, uri, total_stages=1)

    from core.api.routers import wiki_field_security as wfs
    from core.harness.execution.session_events import get_events

    class _P:
        def to_dict(self):
            return {"ok": True}

    monkeypatch.setattr(
        "core.policy.field_level_security.set_field_permission",
        lambda **_k: _P(),
    )
    req = SimpleNamespace(
        entity_uri=uri,
        field_name="f1",
        visibility="all",
        redaction_strategy="mask",
    )
    out = await wfs.set_field_permission_endpoint(req, collection="c1")
    assert out.get("status") == "ok"
    evs = get_events(uri, run_id=uri, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.field_permissions.set"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_models_scoring_profile_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "models.scoring_profile"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import models_route as mr
    from core.harness.execution.session_events import get_events

    # Router resolves: Path(__file__).resolve().parents[4] / config/infra/llm_profile.yaml
    # Point that tree at tmp_path so the real note path runs.
    import core.api.routers.models_route as mr_mod

    fake_file = tmp_path / "models_route.py"
    fake_file.write_text("# stub\n", encoding="utf-8")
    # parents[4] from .../a/b/c/d/e/file.py → a; create depth so parents[4]==tmp_path
    deep = tmp_path / "p0" / "p1" / "p2" / "p3" / "p4"
    deep.mkdir(parents=True)
    deep_file = deep / "models_route.py"
    deep_file.write_text("# stub\n", encoding="utf-8")
    (tmp_path / "config" / "infra").mkdir(parents=True)

    monkeypatch.setattr(mr_mod, "__file__", str(deep_file))
    out = await mr.update_scoring_profile({"fallback": {"x": 1}})
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "models.scoring_profile.update"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workspace_mcp_delete_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "mcp_del_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import mcp_admin as ma
    from core.harness.execution.session_events import get_events

    mgr = MagicMock()
    mgr.get_server.return_value = object()
    monkeypatch.setattr(ma, "_workspace_mcp_manager", lambda: mgr)
    monkeypatch.setattr(ma, "_mcp_manager", lambda: None)
    monkeypatch.setattr(ma, "sync_mcp_runtime", AsyncMock(return_value=None))
    out = await ma.delete_workspace_mcp_server(sid)
    assert out.get("status") == "deleted"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "workspace.mcp.servers.delete"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_harness_config_update_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "harness.config"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import harness as hz
    from core.harness.execution.session_events import get_events

    class _HM:
        async def update_config(self, **_k):
            return {"ok": True}

    monkeypatch.setattr(hz, "_mgr", lambda *_a, **_k: _HM())
    out = await hz.update_harness_config({}, rt=SimpleNamespace())
    assert out.get("status") == "updated"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "harness.config.update"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_mcp_servers_reload_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "mcp.servers.reload"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import mcp_admin as ma
    from core.harness.execution.session_events import get_events

    mgr = MagicMock()
    mgr.get_server_names.return_value = []
    monkeypatch.setattr(ma, "_mcp_manager", lambda: mgr)
    monkeypatch.setattr(ma, "_workspace_mcp_manager", lambda: None)
    monkeypatch.setattr(ma, "sync_mcp_runtime", AsyncMock(return_value=None))
    out = await ma.reload_mcp_servers()
    assert out.get("status") == "reloaded"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "mcp.servers.reload"
        for e in (evs or [])
    )
