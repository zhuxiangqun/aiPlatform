"""Phase G: failure attribution unit tests."""

from __future__ import annotations

import os
from types import SimpleNamespace


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


def test_attribute_sandbox_dead_is_hand():
    from core.harness.observability.failure_attribution import attribute_failure

    attr = attribute_failure("sandbox_dead", failover_reason="sandbox_dead", error_code="EXEC002")
    assert attr["layer"] == "hand"
    assert attr["stall_domain"] == "tool"


def test_attribute_policy_is_brain():
    from core.harness.observability.failure_attribution import attribute_failure

    attr = attribute_failure("policy denied by gate", stall_domain="policy")
    assert attr["layer"] == "brain"


def test_aggregate_and_record(tmp_path):
    store = _reset_store(tmp_path)
    store.create_run("run_g1", "sess_g1", total_stages=1)
    from core.harness.observability.failure_attribution import (
        aggregate_failure_domains,
        record_session_failure_attribution,
    )

    record_session_failure_attribution(
        "sess_g1",
        error_message="sandbox_dead",
        failover_reason="sandbox_dead",
        error_code="EXEC002",
        run_id="run_g1",
        trace_id="tr-1",
    )
    agg = aggregate_failure_domains("sess_g1")
    assert agg["total"] >= 1
    assert agg["by_layer"].get("hand", 0) >= 1


def test_map_sandbox_dead_calls_attribution():
    from core.harness.execution.exec_adapter import map_sandbox_dead

    dead, reason = map_sandbox_dead(
        SimpleNamespace(error="sandbox_dead", error_code="EXEC002")
    )
    assert dead is True and reason == "sandbox_dead"


def test_production_depth_includes_attribution_check():
    from core.harness.observability.production_depth import build_production_depth_report

    report = build_production_depth_report()
    ids = {c.get("id") for c in report.get("checks") or []}
    assert "failure_attribution" in ids


def test_facade_failure_domain_aggregate(tmp_path):
    """G-panel-min: CoreFacade exposes aggregate for diagnostics route."""
    store = _reset_store(tmp_path)
    store.create_run("run_g_panel", "sess_g_panel", total_stages=1)
    from core.api.core_facade import get_failure_domain_aggregate
    from core.harness.observability.failure_attribution import (
        record_session_failure_attribution,
    )

    record_session_failure_attribution(
        "sess_g_panel",
        error_message="sandbox_dead",
        failover_reason="sandbox_dead",
        error_code="EXEC002",
        run_id="run_g_panel",
    )
    agg = get_failure_domain_aggregate("sess_g_panel")
    assert agg["total"] >= 1
    assert agg["by_layer"].get("hand", 0) >= 1
