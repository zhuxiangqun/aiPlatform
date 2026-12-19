"""BudgetLedger / route_class / cost_fuse_pause。"""

from core.harness.assembly.budget_ledger import (
    BudgetLedger,
    cost_fuse_pause,
    median_external_tokens,
    record_budget_ledger,
    resolve_route_class,
)


def test_record_budget_ledger_rollups():
    tc: dict = {}
    led = BudgetLedger(
        route_class="external",
        rules=10,
        task=40,
        completion=50,
        total=100,
        model="m1",
    )
    record_budget_ledger(tc, led)
    assert tc["budget_ledger"]["total"] == 100
    assert tc["budget_rollups"]["external"] == 100
    assert len(tc["budget_ledgers"]) == 1


def test_resolve_route_class_from_trace():
    assert resolve_route_class(trace_context={"route_class": "local"}) == "local"


def test_resolve_route_class_from_adapter_stamp():
    class _A:
        _aiplat_route_class = "external"

    assert resolve_route_class(model=_A()) == "external"


def test_cost_fuse_pause_triggers():
    state = {"_stage_tokens_used": 100, "tokens_budget": 50}
    assert cost_fuse_pause(state) is True
    assert state["phase"] == "paused"
    assert state["cost_fuse_pause"] is True


def test_cost_fuse_pause_under_budget():
    state = {"_stage_tokens_used": 10, "tokens_budget": 50}
    assert cost_fuse_pause(state) is False
    assert state.get("phase") != "paused"


def test_median_external_tokens_n3():
    assert median_external_tokens([100, 200, 300]) == 200
    assert median_external_tokens([]) == 0
