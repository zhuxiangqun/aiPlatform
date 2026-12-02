"""default-path：delivery evaluate / OKF export / fork / reports / slice / ops-console Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_delivery_evaluate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "deliv_eval_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde_delivery_pipeline as dp
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_fde_delivery_session",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.api.core_facade.get_fde_delivery_session",
        lambda *_a, **_k: {"session_id": sid, "status": "ok"},
    )
    out = await dp.evaluate_delivery(sid)
    assert out.get("session_id") == sid
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.delivery.evaluate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_export_okf_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "dom_okf_1"
    store.create_run(did, did, total_stages=1)

    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _Exp:
        async def export(self, *_a, **_k):
            return {"status": "ok", "domain_id": did}

    monkeypatch.setattr("core.api.core_facade.OKFExporter", lambda: _Exp())
    monkeypatch.setattr(
        "apps.fde.api.fde.fde_kb_domain",
        lambda: did,
        raising=False,
    )
    monkeypatch.setattr(
        "apps.fde.api.graph_tenant.fde_kb_domain",
        lambda: did,
        raising=False,
    )
    out = await fde_mod.export_okf({"domain_id": did})
    assert out.get("status") == "ok"
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.knowledge.export_okf"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_fork_branch_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "dom_fork_1"
    store.create_run(did, did, total_stages=1)

    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _Info:
        def to_dict(self):
            return {"domain_id": did, "branch": "feat"}

    class _Mgr:
        def fork(self, *_a, **_k):
            return _Info()

    monkeypatch.setattr(
        "core.api.core_facade.OntologyBranchManager.get",
        lambda: _Mgr(),
    )
    out = await fde_mod.fork_branch(did, {"branch_name": "feat"})
    assert out.get("branch") == "feat"
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.branches.fork"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_reports_generate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "spec_rep_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde_reports as rp
    from core.harness.execution.session_events import get_events

    async def _checklist(_spec):
        return {"passed": 0, "total": 0, "checklist": [], "ready_for_signoff": False}

    monkeypatch.setattr(
        "apps.fde.api.fde_acceptance.acceptance_checklist",
        _checklist,
    )
    monkeypatch.setattr(
        "core.api.core_facade.get_kpi_tracker",
        lambda: SimpleNamespace(get_all=lambda **_k: []),
    )
    out = await rp.generate_report(spec_id=sid, download=False)
    assert "report" in out
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.reports.generate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_slice_bundle_export_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "scen_bundle_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde_slice as sl
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.export_slice_bundle",
        lambda **_k: {"ok": True, "path": "/tmp/x"},
    )
    body = sl.SliceBundleExportRequest(
        scenario_id=sid, app_home="/tmp/app", runtime_mode="thin"
    )
    out = await sl.slice_bundle_export(body)
    assert out.data.get("ok") is True
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.slice.bundle_export"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ops_console_export_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "ops_dom_1"
    store.create_run(did, did, total_stages=1)

    from apps.fde.api import ops_console_routes as oc
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.export_knowledge_ops_console_snapshot",
        lambda *_a, **_k: {"status": "ok"},
    )
    monkeypatch.setattr(oc, "_tenant_from", lambda *_a, **_k: "t1")
    req = MagicMock()
    body = oc.OpsConsoleExportBody(tenant_id="t1", domain_id=did)
    out = await oc.ops_console_export_route(req, body, x_aiplat_tenant_id="t1")
    assert out.get("status") == "ok"
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.ops_console.export"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_rule_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "ont_rb_1"
    store.create_run(did, did, total_stages=1)

    from apps.ontology_editor.api import domain_crud as dc
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(dc, "resolve_request_tenant", lambda *_a, **_k: "t1")
    monkeypatch.setattr(
        "core.api.core_facade.rollback_rule_version",
        lambda *_a, **_k: {"status": "ok", "domain_id": did},
    )
    out = await dc.rollback_rule_version(did, "v1", MagicMock())
    assert out.get("status") == "ok"
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "ontology_editor.rule.rollback"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workbench_promote_request_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "spec_prom_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.workbench.api import workbench as wb
    from core.harness.execution.session_events import get_events

    class _SL:
        def promote_to_platform(self, *_a, **_k):
            return {"ok": True}

    monkeypatch.setattr(
        "core.api.core_facade.get_spec_lifecycle",
        lambda: _SL(),
    )
    out = await wb.promote_to_platform(sid, {"requester": "dev"})
    assert out.get("promotion_status") == "pending"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "workbench.promote.request"
        for e in (evs or [])
    )
