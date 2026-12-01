"""default-path：workspace.agents start/execute + tools.execute 登记 note_external_resume。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_workspace_start_agent_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_ws_agent_start"
    rid = "run_ws_agent_start"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import workspace_agents as wa_mod
    from core.harness.execution.session_events import get_events

    mgr = MagicMock()
    mgr.start_agent = AsyncMock(return_value=True)
    monkeypatch.setattr(wa_mod, "_ws_agent_mgr", lambda _rt=None: mgr)
    monkeypatch.setattr(wa_mod, "autosmoke_enforce", None, raising=False)
    # start path may import gating; force skip by making import fail-safe via monkeypatch
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    # Avoid autosmoke gate import side effects by stubbing the inner import path
    import sys
    fake_gating = MagicMock()
    fake_gating.autosmoke_enforce = None
    monkeypatch.setitem(sys.modules, "core.governance.gating", fake_gating)

    out = await wa_mod.start_workspace_agent("ws_agent_a", rt=None)
    assert out.get("status") == "started"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workspace.agents.start"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workspace_execute_agent_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_ws_agent_exec"
    rid = "run_ws_agent_exec"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import workspace_agents as wa_mod
    from core.harness.execution.session_events import get_events

    agent = SimpleNamespace(
        id="ws_agent_a",
        name="ws_agent_a",
        display_name="WS",
        metadata={},
        config={"max_steps": 3},
        required_skills=[],
        skills=[],
    )
    mgr = MagicMock()
    mgr.get_agent = AsyncMock(return_value=agent)
    monkeypatch.setattr(wa_mod, "_ws_agent_mgr", lambda _rt=None: mgr)
    monkeypatch.setattr(
        wa_mod,
        "_inject_http_request_context",
        lambda payload, *_a, **_k: payload,
    )
    monkeypatch.setattr(wa_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )
    monkeypatch.setattr(
        "core.api.core_facade.run_workspace_agent",
        AsyncMock(return_value={"ok": True, "run_id": rid, "status": "completed"}),
    )
    monkeypatch.setattr(wa_mod, "_audit_execute", AsyncMock())

    import sys

    fake_gating = MagicMock()
    fake_gating.autosmoke_enforce = None
    monkeypatch.setitem(sys.modules, "core.governance.gating", fake_gating)

    http = SimpleNamespace()
    out = await wa_mod.execute_workspace_agent(
        "ws_agent_a",
        {"message": "hi", "session_id": sid},
        http,
        rt=None,
    )
    body = getattr(out, "body", None)
    if body is not None:
        import json

        content = json.loads(body.decode() if isinstance(body, (bytes, bytearray)) else body)
    else:
        content = out
    assert content.get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workspace.agents.execute"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_tools_execute_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_tool_exec"
    rid = "run_tool_exec"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import tools as tools_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        tools_mod,
        "_inject_http_request_context",
        lambda payload, *_a, **_k: payload,
    )
    monkeypatch.setattr(tools_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )
    harness = MagicMock()
    harness.execute = AsyncMock(
        return_value=SimpleNamespace(run_id=rid, status="ok", payload={}, http_status=200)
    )
    monkeypatch.setattr(tools_mod, "get_harness", lambda: harness)
    monkeypatch.setattr(
        tools_mod,
        "wrap_execution_result_as_run_summary",
        lambda _r: {"run_id": rid, "status": "completed", "ok": True},
    )
    monkeypatch.setattr(tools_mod, "_audit_execute", AsyncMock())

    http = SimpleNamespace()
    out = await tools_mod.execute_tool(
        "echo_tool",
        {"input": {"text": "hi"}, "session_id": sid},
        http,
        rt=None,
    )
    body = getattr(out, "body", None)
    if body is not None:
        import json

        content = json.loads(body.decode() if isinstance(body, (bytes, bytearray)) else body)
    else:
        content = out
    assert content.get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "tools.execute"
        for e in (evs or [])
    )
