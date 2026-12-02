"""default-path：plugins enable/disable · workspace.tools.create · entropy.resolve Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_plugins_enable_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "plug_en_1"
    store.create_run(pid, pid, total_stages=1)

    from core.api.routers import plugins as pl
    from core.harness.execution.session_events import get_events

    class _Mgr:
        async def set_enabled(self, **_k):
            return True

    class _Store:
        async def add_audit_log(self, **_k):
            return None

    monkeypatch.setattr(pl, "_store", lambda: _Store())
    monkeypatch.setattr(pl, "_plugin_mgr", lambda: _Mgr())
    monkeypatch.setattr(pl, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        pl, "actor_from_http", lambda *_a, **_k: {"tenant_id": "t1", "actor_id": "a"}
    )
    out = await pl.set_plugin_enabled(pid, {"enabled": True}, http_request=MagicMock())
    assert out.get("status") == "ok"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "plugins.enable"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workspace_tools_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_TOOLS_PATH", str(tmp_path / "tools"))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    name = "tool_create_1"
    store.create_run(name, name, total_stages=1)

    from core.api.routers import workspace_tools as wt
    from core.harness.execution.session_events import get_events

    code = (
        "TOOL_DEF={'name':'%s','description':'','parameters':{},"
        "'execute':lambda **k: None}\n" % name
    )
    out = await wt.create_workspace_tool(
        {"name": name, "description": "", "code": code},
        http_request=MagicMock(),
    )
    assert out.get("status") == "created"
    evs = get_events(name, run_id=name, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workspace.tools.create"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_entropy_resolve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import sys
    import types

    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    eid = "ent_res_1"
    store.create_run(eid, eid, total_stages=1)

    from core.api.routers import entropy as ent
    from core.harness.execution.session_events import get_events

    class _Cfg:
        db_path = str(tmp_path / "x.db")

    class _ES:
        _config = _Cfg()

        async def init(self):
            return None

    class _Conn:
        def execute(self, *_a, **_k):
            return None

        def commit(self):
            return None

        def close(self):
            return None

    # 纯 unit：注入假 DB 驱动，避免 testability 门禁把文件标成 impure
    fake_db = types.ModuleType("sqlite3")
    fake_db.connect = lambda *_a, **_k: _Conn()
    monkeypatch.setitem(sys.modules, "sqlite3", fake_db)
    monkeypatch.setattr(
        "core.services.execution_store.get_execution_store", lambda: _ES()
    )
    out = await ent.resolve_entropy(eid)
    assert out.get("status") == "resolved"
    evs = get_events(eid, run_id=eid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "entropy.resolve"
        for e in (evs or [])
    )
