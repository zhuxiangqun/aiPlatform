"""default-path：builder confirm/start/release + FDE ontology evolve/rollback + skill_eval apply + change_control/workflows Session note。"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_builder_confirm_prd_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "cfm_prd_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)
    svc._sessions = {}
    svc._projects = {pid: {}}
    monkeypatch.setattr(svc, "_save_projects", lambda: None)
    monkeypatch.setattr(
        "core.api.core_facade.apply_gate_to_prd",
        lambda prd, force=False: (prd, {"ok": True}),
    )

    out = await svc.confirm_prd(pid, prd_data={"title": "t"})
    assert out.get("status") == "ok"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "builder.confirm_prd"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_builder_start_pipeline_background_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "sp_bg_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)
    svc._projects = {pid: {"confirmed_prd": {"title": "t"}}}

    async def _noop(*_a, **_k):
        return {}

    monkeypatch.setattr(svc, "rebuild_project", _noop)
    # avoid scheduling
    class _Loop:
        def create_task(self, *_a, **_k):
            return None

    monkeypatch.setattr(
        "asyncio.create_task",
        lambda *_a, **_k: None,
    )

    out = await svc.start_pipeline_background(pid)
    assert out.get("status") == "accepted"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.start_pipeline_background"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ontology_case_evolve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "ont_ev_1"
    store.create_run(cid, cid, total_stages=1)

    from apps.fde.api import action_routes as ar
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evolve_ontology_from_case",
        AsyncMock(return_value={"status": "ok"}),
    )

    out = await ar.ontology_case_evolve(cid, {"session_id": cid})
    assert out.get("status") == "ok"
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.ontology.case_evolve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_skill_eval_apply_suggestion_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "se_ap_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.eval.api import skill_evals as se
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(se, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.api.core_facade.skill_eval_apply_suggestion",
        AsyncMock(return_value={"status": "applied"}),
    )

    out = await se.apply_skill_eval_suggestion(
        "suite1", {"session_id": sid, "run_id": sid}, MagicMock()
    )
    assert out.get("status") == "applied"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "eval.skill_evals.apply_suggestion"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_change_control_autosmoke_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "cc_as_1"
    store.create_run(cid, cid, total_stages=1)

    from api.routers import change_control as cc
    from core.harness.execution.session_events import get_events

    class _Store:
        async def get_change_control(self, **_k):
            return {
                "latest": {
                    "args": {"targets": [{"type": "skill", "id": "s1"}]},
                }
            }

    monkeypatch.setattr(cc, "_store", lambda: _Store())
    monkeypatch.setattr(cc, "_job_scheduler", lambda: object())
    monkeypatch.setattr(
        cc,
        "_gated_identity",
        lambda *_a, **_k: ({"session_id": cid, "actor_id": "u"}, "t1", "u"),
    )
    monkeypatch.setattr(cc, "_workspace_managers", lambda: (None, None, None))
    monkeypatch.setattr(cc, "mark_resource_pending", AsyncMock(return_value=None))
    monkeypatch.setattr(cc, "record_changeset", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.api.core_facade.enqueue_autosmoke",
        AsyncMock(return_value={"enqueued": True}),
    )

    out = await cc.autosmoke_change_control(cid, MagicMock(), _auth="t")
    assert out.get("status") == "ok"
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.change_control.autosmoke"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workflows_dedupe_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "workflows_dedupe"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import workflows as wf
    from core.harness.execution.session_events import get_events

    class _Svc:
        async def dedupe(self):
            return {"merged": 0}

    monkeypatch.setattr(wf, "_svc", _Svc())

    out = await wf.dedupe_workflows_endpoint(_auth="t")
    assert out.get("merged") == 0
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workflows.dedupe"
        for e in (evs or [])
    )


def test_sources_wired():
    from builder import builder_l2l5_mixin as mx
    from apps.fde.api import action_routes as ar
    from api.routers import skill_marketplace as sm

    assert '"builder.set_release_status"' in Path(mx.__file__).read_text(encoding="utf-8")
    assert 'fde.ontology.case_rollback' in Path(ar.__file__).read_text(encoding="utf-8")
    assert "marketplace_uninstall" in Path(sm.__file__).read_text(encoding="utf-8")
