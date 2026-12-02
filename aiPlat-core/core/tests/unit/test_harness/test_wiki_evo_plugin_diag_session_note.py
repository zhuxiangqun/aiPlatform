"""default-path：wiki proposals / evolution / plugins.rollback / memory.cleanup / diagnostics Session note。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_wiki_proposal_approve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "prop_1"
    store.create_run(pid, pid, total_stages=1)

    from core.api.routers import wiki_proposals as wp
    from core.harness.execution.session_events import get_events

    class _S:
        def approve(self, *_a, **_k):
            return True

    monkeypatch.setattr(
        "core.apps.learning.proposal_store.get_proposal_store",
        lambda: _S(),
    )
    out = await wp.approve_proposal(pid, approved_by="admin")
    assert out.get("status") == "merged"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.proposals.approve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_evolution_drills_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "cand_1"
    store.create_run(cid, cid, total_stages=1)

    from core.api.routers import digital_human_evolution as evo
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(evo, "actor_from_http", lambda *_a, **_k: {"actor_id": "a1"})
    monkeypatch.setattr(
        "core.api.core_facade.run_digital_human_evolution_rollback_drill",
        lambda **_k: {"ok": True},
    )
    out = await evo.evolution_drills_run(MagicMock(), {"candidate_id": cid})
    assert out.get("ok") is True
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "digital_human.evolution.drills_run"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_plugins_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "plug_1"
    store.create_run(pid, pid, total_stages=1)

    from core.api.routers import plugins as pl
    from core.harness.execution.session_events import get_events

    class _Mgr:
        async def rollback(self, **_k):
            return {"plugin_id": pid, "version": "1"}

    class _Store:
        async def add_audit_log(self, **_k):
            return None

    monkeypatch.setattr(pl, "_plugin_mgr", lambda: _Mgr())
    monkeypatch.setattr(pl, "_store", lambda: _Store())
    monkeypatch.setattr(pl, "actor_from_http", lambda *_a, **_k: {"tenant_id": "t1", "actor_id": "a"})
    monkeypatch.setattr(pl, "rbac_guard", AsyncMock(return_value=None))
    out = await pl.rollback_plugin(pid, {"version": "1"}, MagicMock())
    assert out.get("status") == "ok"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "plugins.rollback"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_memory_cleanup_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "mem_clean_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import memory as mem
    from core.harness.execution.session_events import get_events

    class _MM:
        async def cleanup_memory(self, *_a, **_k):
            return 3

    monkeypatch.setattr(mem, "_memory_mgr", lambda *_a, **_k: _MM())
    out = await mem.cleanup_memory({"session_id": sid, "max_messages": 10}, rt=None)
    assert out.get("sessions_cleaned") == 3
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "memory.cleanup"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_diagnostics_run_single_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "diag-core"
    store.create_run(rid, rid, total_stages=1)

    from core.api.routers import diagnostics as diag
    from core.harness.execution.session_events import get_events

    class _Reg:
        async def run_category(self, *_a, **_k):
            return {"ok": True}

    monkeypatch.setattr(
        "core.harness.health.registry.HealthCheckRegistry",
        lambda: _Reg(),
    )
    out = await diag.run_single_diagnostic({"category": "core"})
    assert out.get("status") == "ok"
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "diagnostics.run_single"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_self_heal_approve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    fid = "fix_1"
    store.create_run(fid, fid, total_stages=1)

    from core.api.routers import diagnostics as diag
    from core.harness.execution.session_events import get_events

    class _G:
        def approve_fix(self, *_a, **_k):
            return {"status": "approved"}

    monkeypatch.setattr(
        "core.apps.evaluation.self_heal_gate.SelfHealGate",
        lambda: _G(),
    )
    out = await diag.approve_heal_fix(fid)
    assert out.get("status") == "approved"
    evs = get_events(fid, run_id=fid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "diagnostics.self_heal.approve"
        for e in (evs or [])
    )
