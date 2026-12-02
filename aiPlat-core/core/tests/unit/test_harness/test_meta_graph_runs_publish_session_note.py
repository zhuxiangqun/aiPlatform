"""default-path：agents rollback · engine evolution · routing learn Session note（轻量导入）。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_agents_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    aid = "agent_rb_1"
    store.create_run(aid, aid, total_stages=1)

    from core.api.routers import agents as ag
    from core.harness.execution.session_events import get_events

    class _Mgr:
        async def rollback_version(self, *_a, **_k):
            return True

    monkeypatch.setattr(ag, "_agent_mgr", lambda *_a, **_k: _Mgr())
    out = await ag.rollback_agent_version(aid, "v1", rt=None)
    assert out.get("status") == "rolled_back"
    evs = get_events(aid, run_id=aid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "agents.rollback"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_engine_skill_evolution_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sk_evo_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import engine_skills as es
    from core.harness.execution.session_events import get_events

    class _Skill:
        metadata = {"evolution": {"evolution_count": 0}}

    class _Mgr:
        async def get_skill(self, *_a, **_k):
            return _Skill()

        async def update_skill(self, *_a, **_k):
            return True

    monkeypatch.setattr(es, "_skill_mgr", lambda *_a, **_k: _Mgr())
    out = await es.trigger_skill_evolution(sid, {"trigger_type": "manual"}, rt=None)
    assert out.get("status") == "triggered"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "engine.skills.evolution"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_routing_learn_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "routing-learn"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import routing_observability as ro
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.harness.routing.skill_routing.apply_learned_weights",
        lambda: {"updated": 1},
    )
    monkeypatch.setattr("core.api.core_facade.get_all_weights", lambda: {})
    out = await ro.apply_routing_learning(rt=None)
    assert out.get("updated") == 1
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "routing.learn.apply"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_skill_packs_publish_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "pack_1"
    store.create_run(pid, pid, total_stages=1)

    from core.api.routers import skill_packs as sp
    from core.harness.execution.session_events import get_events

    class _Store:
        async def get_skill_pack(self, *_a, **_k):
            return {"pack_id": pid, "manifest": {"skills": []}}

        async def publish_skill_pack_version(self, **_k):
            return {"status": "published", "pack_id": pid}

    monkeypatch.setattr(sp, "_store", lambda: _Store())
    monkeypatch.setattr(sp, "new_change_id", lambda: "chg1")
    monkeypatch.setattr(sp, "_normalize_skill_pack_manifest", lambda m: m or {"skills": []})
    monkeypatch.setattr(sp, "autosmoke_enforce", lambda **_k: False)
    monkeypatch.setattr(sp, "record_changeset", AsyncMock())
    monkeypatch.setattr(sp, "governance_links", lambda **_k: {})
    req = SimpleNamespace(version="1.0.0")
    out = await sp.publish_skill_pack(pid, req)
    assert out.get("change_id") == "chg1"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "skill_packs.publish"
        for e in (evs or [])
    )
