"""default-path：mcp disable · workspace mcp enable/disable · knowledge collection · diag changeset/branch Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_mcp_servers_disable_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "mcp_disable_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import mcp_admin as ma
    from core.harness.execution.session_events import get_events

    mgr = MagicMock()
    mgr.set_enabled.return_value = True
    monkeypatch.setattr(ma, "_mcp_manager", lambda: mgr)
    monkeypatch.setattr(ma, "_workspace_mcp_manager", lambda: None)
    monkeypatch.setattr(
        ma, "sync_mcp_runtime", AsyncMock(return_value=None)
    )
    out = await ma.disable_mcp_server(sid)
    assert out.get("status") == "disabled"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "mcp.servers.disable"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workspace_mcp_enable_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ws_mcp_en_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import mcp_admin as ma
    from core.harness.execution.session_events import get_events

    server = SimpleNamespace(
        transport="http",
        command=None,
        args=None,
        metadata={},
    )
    mgr = MagicMock()
    mgr.get_server.return_value = server
    mgr.set_enabled.return_value = True
    monkeypatch.setattr(ma, "_workspace_mcp_manager", lambda: mgr)
    monkeypatch.setattr(ma, "_mcp_manager", lambda: None)
    monkeypatch.setattr(ma, "_store", lambda: None)
    monkeypatch.setattr(
        ma, "actor_from_http", lambda *_a, **_k: {"actor_id": "t", "tenant_id": ""}
    )
    monkeypatch.setattr(
        ma, "prod_stdio_policy_check", lambda **_k: (True, "")
    )
    monkeypatch.setattr(
        ma, "sync_mcp_runtime", AsyncMock(return_value=None)
    )
    out = await ma.enable_workspace_mcp_server(sid, http_request=MagicMock())
    assert out.get("status") == "enabled"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "workspace.mcp.servers.enable"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workspace_mcp_disable_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ws_mcp_dis_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import mcp_admin as ma
    from core.harness.execution.session_events import get_events

    mgr = MagicMock()
    mgr.set_enabled.return_value = True
    monkeypatch.setattr(ma, "_workspace_mcp_manager", lambda: mgr)
    monkeypatch.setattr(ma, "_mcp_manager", lambda: None)
    monkeypatch.setattr(ma, "_store", lambda: None)
    monkeypatch.setattr(
        ma, "sync_mcp_runtime", AsyncMock(return_value=None)
    )
    out = await ma.disable_workspace_mcp_server(sid)
    assert out.get("status") == "disabled"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "workspace.mcp.servers.disable"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_knowledge_collections_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "col_session_1"
    store.create_run(cid, cid, total_stages=1)

    from core.api.routers import knowledge as kn
    from core.harness.execution.session_events import get_events

    coll = SimpleNamespace(id=cid)

    class _KM:
        async def create_collection(self, **_k):
            return coll

    monkeypatch.setattr(kn, "_km", lambda *_a, **_k: _KM())
    req = SimpleNamespace(name="n", description="", metadata={})
    out = await kn.create_collection(req, rt=SimpleNamespace())
    assert out.get("collection_id") == cid
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "knowledge.collections.create"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_diagnostics_changeset_record_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    change_id = "chg_record_1"
    store.create_run(change_id, change_id, total_stages=1)

    from core.api.routers import diagnostics_repo as dr
    from core.harness.execution.session_events import get_events

    preview = {
        "repo_root": "/tmp/r",
        "branch": "main",
        "head": "abc",
        "working_tree": {},
        "staged": {},
        "diff_sha256": "d",
    }
    monkeypatch.setattr(dr, "_store", lambda: MagicMock())
    monkeypatch.setattr(dr, "new_change_id", lambda: change_id)
    monkeypatch.setattr(
        dr,
        "diagnostics_repo_changeset_preview",
        AsyncMock(return_value=preview),
    )
    monkeypatch.setattr(
        dr,
        "diagnostics_repo_staged_preview",
        AsyncMock(return_value={"staged_files": [], "patch_sha256": None}),
    )
    monkeypatch.setattr(dr, "record_changeset", AsyncMock(return_value=None))
    monkeypatch.setattr(dr, "_approval_manager", lambda: None)
    monkeypatch.setattr(
        "core.api.facades.security_facade.get_exec_backend",
        AsyncMock(return_value="local"),
    )
    req = SimpleNamespace(
        repo_root="/tmp/r",
        note="",
        run_tests=False,
        require_approval=False,
        approval_request_id=None,
        user_id="admin",
    )
    out = await dr.diagnostics_repo_changeset_record(req)
    assert out.get("status") == "recorded"
    assert out.get("change_id") == change_id
    evs = get_events(change_id, run_id=change_id, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "diagnostics.repo.changeset.record"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_diagnostics_git_branch_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    change_id = "chg_branch_1"
    store.create_run(change_id, change_id, total_stages=1)

    from core.api.routers import diagnostics_repo as dr
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(dr, "_store", lambda: MagicMock())
    monkeypatch.setattr(dr, "_validate_git_repo", lambda *_a, **_k: None)
    monkeypatch.setattr(dr, "_approval_manager", lambda: None)
    monkeypatch.setattr(dr, "record_changeset", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.api.facades.security_facade.get_exec_backend",
        AsyncMock(return_value="local"),
    )

    def _run_git(_root, args, timeout_s=10):
        if args[:2] == ["rev-parse", "HEAD"]:
            return "deadbeef"
        if args[:2] == ["rev-parse", "--abbrev-ref"]:
            return "feat/x"
        return ""

    monkeypatch.setattr(dr, "_run_git", _run_git)
    req = SimpleNamespace(
        repo_root=str(tmp_path),
        branch="feat/x",
        base="",
        checkout=True,
        require_approval=False,
        approval_request_id=None,
        user_id="admin",
        change_id=change_id,
        details="",
    )
    out = await dr.diagnostics_repo_git_branch(req)
    assert out.get("status") == "ok"
    evs = get_events(change_id, run_id=change_id, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "diagnostics.repo.git.branch"
        for e in (evs or [])
    )
