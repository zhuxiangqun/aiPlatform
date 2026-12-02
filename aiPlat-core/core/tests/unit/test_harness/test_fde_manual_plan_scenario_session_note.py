"""default-path：fde.delivery_plan.refresh Session note（kickoff 300 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_fde_delivery_plan_refresh_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    ns = "cust_ns_1"
    store.create_run(ns, ns, total_stages=1)

    from apps.fde.api import fde_delivery_plan as dp
    from apps.fde.api.schemas import DeliveryPlanRefreshRequest
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.get_fde_delivery_plan",
        lambda *_a, **_k: {"customer_namespace": ns, "steps": []},
    )
    out = await dp.refresh_delivery_plan(
        DeliveryPlanRefreshRequest(customer_namespace=ns)
    )
    assert out.data.get("customer_namespace") == ns
    evs = get_events(ns, run_id=ns, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.delivery_plan.refresh"
        for e in (evs or [])
    )
