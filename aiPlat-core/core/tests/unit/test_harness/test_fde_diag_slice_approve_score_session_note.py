"""default-path：FDE 四问/slice/sandbox + approvals + ontology score + record/workbench Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_four_questions_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "four_q_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde_diagnostics_v2 as diag_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.apps.fde.service.four_questions.evaluate_four_questions",
        lambda *_a, **_k: {"score": 80, "run_id": sid},
    )

    out = await diag_mod.four_questions_evaluate({"session_id": sid})
    assert out.get("ok") is True
    evs = get_events(sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.diagnostics.four_questions"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_slice_offline_evaluate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "slice_off_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import fde_slice as sl_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_slice_offline_policy",
        lambda **_k: {"run_id": rid, "allowed": True},
    )

    body = sl_mod.SliceOfflineEvalRequest(
        last_bundle_validated_at="2026-01-01T00:00:00Z"
    )
    out = await sl_mod.slice_offline_evaluate(body)
    assert getattr(out, "data", None) or (isinstance(out, dict) and out.get("data"))
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.slice.offline_evaluate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_training_sandbox_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_DATA_DIR", str(tmp_path / "data"))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "training-default"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde_handover_v2 as ho_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.get_profile_manager",
        lambda: MagicMock(),
    )

    out = await ho_mod.create_training_sandbox(
        {"session_id": sid, "spec_id": "default", "trainee_count": 2}
    )
    assert out.get("status") == "created"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.training.sandbox_create"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ontology_evaluate_batch_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ont_score_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.ontology_editor.api import scoring_crud as sc_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(sc_mod, "resolve_request_tenant", lambda *_a, **_k: "t1")
    monkeypatch.setattr(
        "core.api.core_facade.get_ontology_domain_schema",
        lambda *_a, **_k: {},
    )
    model = SimpleNamespace(name="m1")
    monkeypatch.setattr(
        "core.api.core_facade.load_models",
        lambda *_a, **_k: [model],
    )
    monkeypatch.setattr(
        "core.api.core_facade.evaluate_batch",
        lambda *_a, **_k: [],
    )

    out = await sc_mod.evaluate_batch(
        "d1",
        "m1",
        {"class_name": "Entity", "session_id": sid},
        MagicMock(),
    )
    assert out.get("total_evaluated") == 0
    evs = get_events(sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "ontology_editor.scoring.evaluate_batch"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_approvals_approve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "appr_1"
    store.create_run(rid, rid, total_stages=1)

    from api.routers import approvals as ap_mod
    from core.harness.execution.session_events import get_events

    class _Req:
        status = SimpleNamespace(value="approved")
        request_id = rid
        metadata = {"session_id": rid, "run_id": rid}

        def is_expired(self):
            return False

    class _Mgr:
        def get_request(self, *_a, **_k):
            return _Req()

        async def approve(self, **_k):
            return _Req()

    monkeypatch.setattr(ap_mod, "_approval_mgr", lambda: _Mgr())
    monkeypatch.setattr(ap_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(ap_mod, "_store", lambda: None)
    # G2：签批人须可信身份，禁 body 默认 admin
    monkeypatch.setattr(
        "api.rest.routes._resolve_identity",
        lambda *_a, **_k: SimpleNamespace(actor_id="tester"),
    )

    out = await ap_mod.approve_request(
        rid, {"session_id": rid, "approved_by": "admin"}, MagicMock(), _auth="t"
    )
    assert out.get("request_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.approvals.approve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_record_validate_transition_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "rec_tr_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import record_semantics_routes as rs_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.validate_record_transition",
        lambda **_k: {"run_id": rid, "ok": True},
    )

    body = rs_mod.ValidateTransitionBody(
        machine="fact", from_state="draft", to_state="published"
    )
    out = await rs_mod.validate_record_transition_route(body=body)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.record_semantics.validate_transition"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workbench_feedback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "wb_fb_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.workbench.api import workbench as wb_mod
    from core.harness.execution.session_events import get_events

    class _Col:
        async def record(self, **_k):
            return None

    monkeypatch.setattr(
        "core.api.core_facade.get_implicit_feedback_collector",
        lambda: _Col(),
    )

    out = await wb_mod.submit_feedback(rid, {"session_id": rid, "rating": 5})
    assert out.get("recorded") is True
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "workbench.feedback.submit"
        for e in (evs or [])
    )
