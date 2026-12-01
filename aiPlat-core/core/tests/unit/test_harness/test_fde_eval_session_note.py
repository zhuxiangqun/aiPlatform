"""default-path：FDE actions/package/e2e + arena/kb_eval Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_fde_action_execute_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_fde_act"
    rid = "run_fde_act"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import action_routes as ar_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        ar_mod,
        "_resolve_role_from_request",
        lambda *_a, **_k: "analyst",
    )
    monkeypatch.setattr(
        "core.api.core_facade.check_graph_entity_acl",
        lambda *_a, **_k: True,
    )
    monkeypatch.setattr(
        "core.api.core_facade.execute_action",
        AsyncMock(return_value={"status": "executed", "run_id": rid, "action_id": "a1"}),
    )

    http = MagicMock()
    http.headers = {}
    out = await ar_mod.execute_action(
        {
            "action_id": "platform_action:x",
            "entity_id": "e1",
            "session_id": sid,
            "params": {},
        },
        http,
    )
    assert out.get("status") == "executed"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.actions.execute"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_fde_package_start_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "fde-package-deadbeef"
    rid = "deadbeef"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(fde_mod.uuid, "uuid4", lambda: SimpleNamespace(hex="deadbeef00"))

    def _discard_task(coro, *_a, **_k):
        # 吞掉后台协程，避免 RuntimeWarning: never awaited
        try:
            coro.close()
        except Exception:
            pass
        return MagicMock()

    monkeypatch.setattr(fde_mod.asyncio, "create_task", _discard_task)
    monkeypatch.setattr(fde_mod, "_bg_package", AsyncMock())

    out = await fde_mod.start_package()
    assert out.get("status") == "running"
    task_id = out.get("task_id")
    evs = get_events(f"fde-package-{task_id}", run_id=task_id, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.package.start"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_arena_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_arena"
    rid = "run_arena"
    store.create_run(rid, sid, total_stages=1)

    from apps.eval.api import arena_wiring as aw_mod
    from core.harness.execution.session_events import get_events

    # 模块顶层已 from core_facade import arena_run_round_robin — 打本地绑定
    monkeypatch.setattr(
        aw_mod,
        "arena_run_round_robin",
        AsyncMock(return_value={"ok": True}),
    )
    monkeypatch.setattr(
        "core.api.core_facade.attach_eval_protocol",
        lambda out, *_a, **_k: out,
    )
    monkeypatch.setattr(
        "core.api.core_facade.eval_protocol_from_generic",
        lambda **_k: {},
    )

    out = await aw_mod.run_arena(
        {
            "contenders": [{"name": "a", "fn": "f"}],
            "session_id": sid,
        }
    )
    assert out.get("ok") is True
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "eval.arena.run"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_kb_eval_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_kb_eval"
    rid = "run_kb_eval"
    store.create_run(rid, sid, total_stages=1)

    from apps.eval.api import kb_eval as kb_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.kb_eval_run",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )

    out = await kb_mod.run_evaluation({"session_id": sid})
    assert out.get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "eval.kb_eval.run"
        for e in (evs or [])
    )
