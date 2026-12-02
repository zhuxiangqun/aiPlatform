"""default-path：builder runtime/regenerate/merge + gate/learning rollback + approvals.replay Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


@pytest.mark.asyncio
async def test_builder_runtime_launch_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "rt_launch_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)
    monkeypatch.setattr(
        "builder.app_runtime.launch",
        lambda *_a, **_k: {"status": "launched", "project_id": pid},
    )

    out = await svc.runtime_launch(pid)
    assert out.get("status") == "launched"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.runtime.launch"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_builder_runtime_stop_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "rt_stop_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)
    monkeypatch.setattr(
        "builder.app_runtime.stop",
        lambda *_a, **_k: {"status": "stopped"},
    )

    out = await svc.runtime_stop(pid)
    assert out.get("status") == "stopped"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "builder.runtime.stop"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_builder_regenerate_stage_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "regen_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)
    svc._projects = {pid: {"team_stages": []}}
    monkeypatch.setattr(svc, "_sync_team_stages", lambda *_a, **_k: None)
    monkeypatch.setattr(svc, "_build_stage_config", lambda *_a, **_k: {})
    monkeypatch.setattr(svc, "_load_pipeline_state", lambda *_a, **_k: {})
    monkeypatch.setattr(svc, "_record_t4a_friction", lambda *_a, **_k: {})

    class _Client:
        async def stage_operation(self, *_a, **_k):
            return {"status": "accepted"}

    monkeypatch.setattr(
        "builder.pipeline_orchestrator_client.PipelineOrchestratorClient",
        lambda: _Client(),
    )

    out = await svc.regenerate_stage(pid, "code_gen", "fix")
    assert out.get("status") == "regenerating"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.regenerate_stage"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_gate_policy_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "gp_rb_1"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import gate_policies as gp_mod
    from core.harness.execution.session_events import get_events

    policy = {
        "policy_id": "p1",
        "version": 2,
        "updated_at": 1.0,
        "config": {"a": 1},
        "revisions": [
            {"version": 1, "updated_at": 0.5, "config": {"a": 0}, "sha256": "x"},
        ],
    }

    monkeypatch.setattr(gp_mod, "_store", lambda *_a, **_k: object())
    monkeypatch.setattr(gp_mod, "_normalize_policy_id", lambda x: str(x))
    monkeypatch.setattr(gp_mod, "_load_all", lambda *_a, **_k: {"items": [policy]})
    monkeypatch.setattr(gp_mod, "_save_all", lambda *_a, **_k: None)
    monkeypatch.setattr(gp_mod, "_sha", lambda *_a, **_k: "sha")
    monkeypatch.setattr(gp_mod, "new_change_id", lambda: sid)
    monkeypatch.setattr(gp_mod, "record_changeset", lambda **_k: None)
    monkeypatch.setattr(
        gp_mod, "_identity_from_http", lambda *_a, **_k: ("u1", "t1")
    )
    monkeypatch.setattr(gp_mod, "governance_links", lambda **_k: {})

    # record_changeset is awaited
    async def _rc(**_k):
        return None

    monkeypatch.setattr(gp_mod, "record_changeset", _rc)
    async def _save(*_a, **_k):
        return None

    monkeypatch.setattr(gp_mod, "_save_all", _save)
    async def _load(*_a, **_k):
        return {"items": [dict(policy)]}

    monkeypatch.setattr(gp_mod, "_load_all", _load)

    out = await gp_mod.rollback_gate_policy(
        "p1", {"version": 1, "session_id": sid}, MagicMock()
    )
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "governance.gate_policies.rollback"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_approvals_replay_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "appr_replay_1"
    store.create_run(rid, rid, total_stages=1)

    from api.routers import approvals as ap_mod
    from core.api.core_facade import RequestStatus
    from core.harness.execution.session_events import get_events

    class _Req:
        status = RequestStatus.APPROVED
        operation = "unknown:op"
        user_id = "admin"
        metadata = {"session_id": rid, "run_id": rid}

    class _Mgr:
        def get_request(self, *_a, **_k):
            return _Req()

    monkeypatch.setattr(ap_mod, "_approval_mgr", lambda: _Mgr())
    monkeypatch.setattr(ap_mod, "_store", lambda: None)

    # unsupported op raises after note — catch and assert note landed
    with pytest.raises(Exception):
        await ap_mod.replay_approval(
            rid, {"session_id": rid}, MagicMock(), _auth="t"
        )

    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.approvals.replay"
        for e in (evs or [])
    )


def test_learning_rollback_source_wired():
    from apps.learning.api import learning_releases as lr_mod

    src = open(lr_mod.__file__, encoding="utf-8").read()
    assert 'source="learning.releases.rollback"' in src


def test_builder_merge_apply_source_wired():
    from builder import builder_l2l5_mixin as mx

    src = open(mx.__file__, encoding="utf-8").read()
    assert 'source="builder.merge_apply"' in src
