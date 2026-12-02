"""default-path：lv4 evaluate / SLO / deployed-rbac / workbench promote Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_lv4_fp_evaluate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "lv4_fp_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import lv4_false_positive_routes as lv_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_lv4_false_positive",
        lambda **_k: {"run_id": rid, "ok": True},
    )

    body = lv_mod.EvalBody(
        action_id="a1", total=100, false_positives=0
    )
    out = await lv_mod.evaluate_lv4_fp_gate_route(body=body)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.lv4_false_positive.evaluate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_lv4_auto_close_evaluate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "lv4_ac_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import lv4_false_positive_routes as lv_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_bounded_lv4_auto_close",
        lambda **_k: {"run_id": rid, "status": "ok"},
    )

    body = lv_mod.BoundedAutoCloseBody(
        action_id="a1", total=100, false_positives=0
    )
    out = await lv_mod.evaluate_bounded_lv4_auto_close_route(body=body)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.lv4_auto_close.evaluate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_lv4_auto_close_product_evaluate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "lv4_ac_p_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import lv4_false_positive_routes as lv_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_bounded_lv4_auto_close_product",
        lambda **_k: {"run_id": rid, "status": "ok"},
    )

    body = lv_mod.BoundedAutoCloseBody(
        action_id="a1", total=100, false_positives=0, approval_attested=True
    )
    out = await lv_mod.evaluate_bounded_lv4_auto_close_product_route(body=body)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.lv4_auto_close.product_evaluate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_slo_attainment_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "slo_att_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import slo_routes as slo_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_knowledge_slo_attainment_window",
        lambda *_a, **_k: {"run_id": rid, "status": "ok"},
    )

    req = MagicMock()
    req.json = AsyncMock(
        return_value={"tenant_id": "t1", "session_id": rid, "window_hours": 24}
    )
    out = await slo_mod.slo_evaluate_attainment_route(req, x_aiplat_tenant_id=None)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.slo.evaluate_attainment"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_slo_alerts_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "slo_al_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import slo_routes as slo_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_knowledge_slo_alert_candidates",
        lambda *_a, **_k: {"run_id": rid, "status": "ok"},
    )

    req = MagicMock()
    req.json = AsyncMock(
        return_value={"tenant_id": "t1", "session_id": rid, "window_hours": 24}
    )
    out = await slo_mod.slo_evaluate_alerts_route(req, x_aiplat_tenant_id=None)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.slo.evaluate_alerts"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_deployed_rbac_permission_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "rbac_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import deployed_rbac_routes as rb_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_deployed_rbac_permission",
        lambda **_k: {"run_id": rid, "allowed": True},
    )

    body = rb_mod.PermissionBody(
        role="admin",
        action="read",
        actor_tenant="t1",
        target_tenant="t1",
    )
    out = await rb_mod.evaluate_deployed_rbac_permission_route(body=body)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.deployed_rbac.evaluate_permission"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workbench_promote_approve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "spec_promote_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.workbench.api import workbench as wb_mod
    from core.harness.execution.session_events import get_events

    class _SL:
        def promote_approve(self, *_a, **_k):
            return SimpleNamespace(promotion_reviewer="architect")

    monkeypatch.setattr(
        "core.api.core_facade.get_spec_lifecycle",
        lambda: _SL(),
    )

    out = await wb_mod.approve_promotion(
        sid, {"session_id": sid, "reviewer": "architect"}
    )
    assert out.get("promotion_status") == "approved"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "workbench.promote.approve"
        for e in (evs or [])
    )
