"""default-path：FDE suite/scan + ops prune + onboarding evidence Session note。"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_unified_audit_suite_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "ua_suite_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import unified_audit_routes as ua_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.run_fact_unified_audit_view_suite",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )

    out = await ua_mod.run_unified_audit_suite_route(tenant_id="t1", domain_id="")
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.unified_audit.suite"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_vendor_matrix_suite_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "vendor_mx_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import datasource_vendor_matrix_routes as vm_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.fact_ledger_run_datasource_vendor_matrix_suite",
        lambda: {"run_id": rid, "ok": True},
    )

    out = await vm_mod.run_vendor_matrix_suite_route()
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.datasource.vendor_matrix.suite"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_source_policy_scan_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sp_scan_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import source_policy_routes as sp_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.scan_and_record_conflicts",
        AsyncMock(return_value=[]),
    )
    # 固定 uuid 回退 sid，使 note 与 create_run 对齐
    monkeypatch.setattr(
        "uuid.uuid4",
        lambda: SimpleNamespace(hex="sp_scan_1xxxx"),
    )

    # patch note path: force session_id via wrapping note_external_resume
    from core.api import core_facade as cf

    real_note = cf.note_external_resume

    def _note(session_id, **kw):
        return real_note(sid, **{**kw, "run_id": sid})

    monkeypatch.setattr(
        "core.api.core_facade.note_external_resume",
        _note,
    )

    body = sp_mod.ScanConflictsBody(collection_id="c1")
    out = await sp_mod.scan_conflicts_route(body=body, tenant_id="t1")
    assert "conflicts" in out
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.source_policy.scan_conflicts"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_record_semantics_scan_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "rec_scan_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import record_semantics_routes as rs_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.scan_record_semantics_facts",
        AsyncMock(return_value={"run_id": rid, "violations": []}),
    )

    body = rs_mod.ScanBody()
    out = await rs_mod.scan_record_semantics_route(body=body, tenant_id="t1")
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.record_semantics.scan"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ops_prune_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ops_prune_1"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import ops_exports as ops_mod
    from core.harness.execution.session_events import get_events

    class _Store:
        async def prune(self, **_k):
            return {"n": 0}

        async def add_audit_log(self, **_k):
            return None

    monkeypatch.setattr(ops_mod, "_store", lambda *_a, **_k: _Store())
    monkeypatch.setattr(ops_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        ops_mod,
        "actor_from_http",
        lambda *_a, **_k: {"session_id": sid, "tenant_id": "t1", "actor_id": "a"},
    )

    out = await ops_mod.ops_prune(
        {"session_id": sid}, MagicMock(), rt=MagicMock()
    )
    assert out.get("ok") is True
    evs = get_events(sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "platform.ops.prune"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_onboarding_evidence_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "onb_ev_1"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import onboarding as ob_mod
    from core.harness.execution.session_events import get_events

    class _Store:
        async def create_onboarding_evidence(self, **_k):
            return {"id": sid, "links": {}}

        async def add_syscall_event(self, *_a, **_k):
            return None

        async def update_onboarding_evidence_links(self, **_k):
            return None

        async def add_audit_log(self, **_k):
            return None

    monkeypatch.setattr(ob_mod, "_store", lambda: _Store())
    monkeypatch.setattr(
        ob_mod,
        "actor_from_http",
        lambda *_a, **_k: {"session_id": sid, "tenant_id": "t1", "actor_id": "a"},
    )

    out = await ob_mod.create_onboarding_evidence(
        {
            "session_id": sid,
            "step_key": "s1",
            "action": "done",
            "status": "ok",
        },
        MagicMock(),
        _auth="t",
    )
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.onboarding.evidence_create"
        for e in (evs or [])
    )


def test_suite_sources_wired():
    """其余 suite 面以源码接线断言覆盖。"""
    root = Path(__file__).resolve().parents[5]
    checks = [
        (
            root / "aiPlat-platform/apps/fde/api/unified_audit_routes.py",
            'source="fde.unified_audit.bus_suite"',
        ),
        (
            root / "aiPlat-platform/apps/fde/api/fact_query_audit_routes.py",
            'source="fde.fact_query_audit.suite"',
        ),
        (
            root
            / "aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py",
            'source="fde.query_abstain_citations.suite"',
        ),
        (
            root / "aiPlat-platform/apps/fde/api/record_semantics_routes.py",
            'source="fde.record_semantics.suite"',
        ),
    ]
    for path, needle in checks:
        assert needle in path.read_text(encoding="utf-8"), path
