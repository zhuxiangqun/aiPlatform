"""default-path：workspace/engine skill restore·rollback + agent rollback + pipeline resume + snapshot/rule deploy Session note。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_workspace_skill_restore_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ws_sk_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import workspace_skills as ws
    from core.harness.execution.session_events import get_events

    class _Mgr:
        async def restore_skill(self, *_a, **_k):
            return True

    monkeypatch.setattr(ws, "_ws_skill_mgr", lambda *_a, **_k: _Mgr())
    monkeypatch.setattr(ws, "_store", lambda *_a, **_k: None)
    out = await ws.restore_workspace_skill(sid, http_request=None, rt=None)
    assert out.get("status") == "enabled"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "workspace.skills.restore"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_engine_skill_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "eng_sk_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import engine_skills as es
    from core.harness.execution.session_events import get_events

    class _Reg:
        def rollback_version(self, *_a, **_k):
            return True

        def get_active_version(self, *_a, **_k):
            return "v1"

        def get_version(self, *_a, **_k):
            return None

    monkeypatch.setattr(es, "get_skill_registry", lambda: _Reg())
    out = await es.rollback_skill_version(sid, "v1")
    assert out.get("status") == "rolled_back"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "engine.skills.rollback"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workspace_agent_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    aid = "ws_ag_1"
    store.create_run(aid, aid, total_stages=1)

    from core.api.routers import workspace_agents as wa
    from core.harness.execution.session_events import get_events

    class _Mgr:
        async def rollback_version(self, *_a, **_k):
            return True

    monkeypatch.setattr(wa, "_ws_agent_mgr", lambda *_a, **_k: _Mgr())
    out = await wa.rollback_workspace_agent_version(aid, "v2", rt=None)
    assert out.get("status") == "rolled_back"
    evs = get_events(aid, run_id=aid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "workspace.agents.rollback"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_snapshot_restore_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "dom_snap_1"
    store.create_run(did, did, total_stages=1)

    from core.api.routers import wiki_ontology_engine as wo
    from core.harness.execution.session_events import get_events

    class _G:
        def restore_snapshot(self, *_a, **_k):
            return {"ok": True}

    monkeypatch.setattr(wo, "_graph_tenant", lambda: "t1")
    monkeypatch.setattr(
        "core.api.core_facade.GraphIndex.load",
        lambda *_a, **_k: _G(),
    )
    out = await wo.restore_graph_snapshot(did, {"snapshot_id": 9})
    assert out.get("ok") is True
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.ontology.snapshot_restore"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_deploy_rule_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "dom_rule_1"
    store.create_run(did, did, total_stages=1)

    from core.api.routers import knowledge_graph as kg
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.apps.evaluation.rule_designer.deploy_rule",
        lambda *_a, **_k: {"deployed": True},
    )
    out = await kg.deploy_rule(did, {"name": "r1"})
    assert out.get("deployed") is True
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "knowledge_graph.rules.deploy"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_cross_validation_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "dom_cv_1"
    store.create_run(did, did, total_stages=1)

    from core.api.routers import diagnostics as diag
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.cross_validation_verify",
        lambda *_a, **_k: {"ok": True},
    )
    out = await diag.run_cross_validation({"domain_id": did, "output": {}})
    assert out.get("ok") is True
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "diagnostics.cross_validation"
        for e in (evs or [])
    )
