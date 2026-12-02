"""default-path：builder HITL approve/reject + ontology CR + FDE action approval + prompt publish Session note。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_builder_approve_stage_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "bld_appr_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)

    class _Client:
        async def resolve_hitl(self, *_a, **_k):
            return {"status": "resolved"}

    monkeypatch.setattr(
        "builder.pipeline_orchestrator_client.PipelineOrchestratorClient",
        lambda: _Client(),
    )

    out = await svc.approve_stage(pid, feedback="ok")
    assert out.get("status") == "ok"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.approve_stage"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_builder_reject_stage_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "bld_rej_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)
    monkeypatch.setattr(svc, "_record_t4a_friction", lambda *_a, **_k: {})

    class _Client:
        async def resolve_hitl(self, *_a, **_k):
            return {"status": "resolved"}

    monkeypatch.setattr(
        "builder.pipeline_orchestrator_client.PipelineOrchestratorClient",
        lambda: _Client(),
    )

    out = await svc.reject_stage(pid, feedback="no")
    assert out.get("status") == "ok"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.reject_stage"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ontology_cr_approve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "ont_cr_ap_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.ontology_editor.api import governance_crud as gov_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(gov_mod, "resolve_request_tenant", lambda *_a, **_k: "t1")
    monkeypatch.setattr(
        "core.api.core_facade.approve",
        lambda *_a, **_k: {"status": "approved"},
    )

    out = await gov_mod.approve_request(
        rid, {"session_id": rid, "approved_by": "admin"}, MagicMock()
    )
    assert out.get("status") == "approved" or out.get("tenant_id") == "t1"
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "ontology.governance.cr_approve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ontology_cr_reject_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "ont_cr_rj_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.ontology_editor.api import governance_crud as gov_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(gov_mod, "resolve_request_tenant", lambda *_a, **_k: "t1")
    monkeypatch.setattr(
        "core.api.core_facade.reject",
        lambda *_a, **_k: {"status": "rejected"},
    )

    out = await gov_mod.reject_request(
        rid, {"session_id": rid, "rejected_by": "admin"}, MagicMock()
    )
    assert out.get("status") == "rejected" or out.get("tenant_id") == "t1"
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "ontology.governance.cr_reject"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_fde_action_approval_approve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    lid = "act_ap_1"
    store.create_run(lid, lid, total_stages=1)

    from apps.fde.api import action_routes as ar_mod
    from core.harness.execution.session_events import get_events

    class _Reg:
        async def approve(self, *_a, **_k):
            return {"status": "approved", "lock_id": lid}

    monkeypatch.setattr(
        "core.api.core_facade.get_action_registry", lambda: _Reg()
    )

    out = await ar_mod.approve_action(lid, {"session_id": lid})
    assert out.get("status") == "approved"
    evs = get_events(lid, run_id=lid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.actions.approval_approve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_fde_action_approval_reject_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    lid = "act_rj_1"
    store.create_run(lid, lid, total_stages=1)

    from apps.fde.api import action_routes as ar_mod
    from core.harness.execution.session_events import get_events

    class _Reg:
        async def reject(self, *_a, **_k):
            return {"status": "rejected", "lock_id": lid}

    monkeypatch.setattr(
        "core.api.core_facade.get_action_registry", lambda: _Reg()
    )

    out = await ar_mod.reject_action(lid, {"session_id": lid, "reason": "x"})
    assert out.get("status") == "rejected"
    evs = get_events(lid, run_id=lid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.actions.approval_reject"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_prompt_template_publish_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    tid = "tpl_pub_1"
    store.create_run(tid, tid, total_stages=1)

    from apps.prompt.api import prompt_app as pa_mod
    from core.harness.execution.session_events import get_events

    class _DB:
        async def execute(self, *_a, **_k):
            return None

        async def commit(self):
            return None

    class _Store:
        db = _DB()

        async def get_prompt_app_template(self, **_k):
            return {
                "name": "t",
                "category": "c",
                "tags": "[]",
                "system_prompt": "",
                "user_prompt": "",
                "assistant_prompt": "",
                "variables": "[]",
            }

        async def upsert_prompt_app_template(self, **_k):
            return True

    monkeypatch.setattr(pa_mod, "_store", lambda: _Store())
    monkeypatch.setattr(pa_mod, "_verify_template_signature", lambda *_a, **_k: True)
    monkeypatch.setattr(pa_mod, "_record_changeset", AsyncMock(return_value=None))

    out = await pa_mod.publish_template(tid)
    assert out.get("status") == "published"
    evs = get_events(tid, run_id=tid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "prompt.app.template_publish"
        for e in (evs or [])
    )
