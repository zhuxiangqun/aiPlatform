"""default-path：checkpoint request/resolve · wiki rollback · hitl resolve Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_checkpoint_request_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "run_ckpt_req_1"
    store.create_run(rid, rid, total_stages=1)

    from core.api.routers import runs as runs_mod
    from core.harness.execution.session_events import get_events

    class _ExecStore:
        async def get_run_summary(self, **_k):
            return {"run_id": rid, "trace_id": "t1", "tenant_id": "default"}

        async def append_run_event(self, **_k):
            return None

    monkeypatch.setattr(runs_mod, "_store", lambda *_a, **_k: _ExecStore())
    monkeypatch.setattr(runs_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        runs_mod,
        "actor_from_http",
        lambda *_a, **_k: {"actor_id": "u1", "actor_role": "admin", "tenant_id": "default"},
    )
    monkeypatch.setattr(
        "core.utils.ids.new_prefixed_id",
        lambda *_a, **_k: "ckpt_1",
    )
    out = await runs_mod.request_checkpoint(rid, {}, MagicMock(), rt=None)
    assert out.get("status") == "ok"
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "runs.checkpoints.request"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_checkpoint_resolve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "run_ckpt_res_1"
    store.create_run(rid, rid, total_stages=1)

    from core.api.routers import runs as runs_mod
    from core.harness.execution.session_events import get_events

    class _ExecStore:
        async def get_run_summary(self, **_k):
            return {"run_id": rid, "trace_id": "t1", "tenant_id": "default"}

        async def append_run_event(self, **_k):
            return None

    monkeypatch.setattr(runs_mod, "_store", lambda *_a, **_k: _ExecStore())
    monkeypatch.setattr(runs_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        runs_mod,
        "actor_from_http",
        lambda *_a, **_k: {"actor_id": "u1", "actor_role": "admin", "tenant_id": "default"},
    )
    out = await runs_mod.resolve_checkpoint(
        rid, "ckpt_1", {"decision": "approved"}, MagicMock(), rt=None
    )
    assert out.get("status") == "ok"
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "runs.checkpoints.resolve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    title = "Page A"
    store.create_run(title, title, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.harness.knowledge.wiki_engine.rollback_page",
        lambda *_a, **_k: True,
    )
    out = await wiki_mod.wiki_rollback(title, index=-1, collection="default")
    assert out.get("status") == "rolled_back"
    evs = get_events(title, run_id=title, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.rollback"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_pipeline_hitl_resolve_direct_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "proj_hitl_1"
    store.create_run(pid, pid, total_stages=1)

    from core.api.routers import pipeline_execution as pe
    from core.harness.execution.session_events import get_events

    engine = SimpleNamespace(approve=lambda *_a, **_k: None, reject=lambda *_a, **_k: None)
    monkeypatch.setattr(
        "core.api.core_facade.get_running_pipeline",
        lambda *_a, **_k: engine,
    )

    class _Req:
        async def json(self):
            return {"action": "approve", "feedback": "ok"}

    out = await pe.pipeline_hitl_resolve(pid, _Req())
    assert out.get("status") == "resolved"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "pipeline.hitl_resolve"
        for e in (evs or [])
    )
