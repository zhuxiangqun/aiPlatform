"""BudgetLedger / route_class / cost_fuse_pause。"""

from core.harness.assembly.budget_ledger import (
    BudgetLedger,
    build_external_baseline_receipt,
    compare_external_baselines,
    cost_fuse_pause,
    external_tokens_from_run_state,
    median_external_tokens,
    record_budget_ledger,
    resolve_route_class,
    rollup_ledger_to_stage_tokens,
    sum_external_tokens_from_stage_map,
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


def test_sum_external_from_stage_map_and_run_state():
    st = {
        "s1": {"tokens": 100, "route_external": 80, "route_local": 20},
        "s2": {"tokens": 50, "route_external": 50},
    }
    assert sum_external_tokens_from_stage_map(st) == 130
    assert external_tokens_from_run_state({"stage_tokens": st}) == 130
    assert external_tokens_from_run_state({"budget_rollups": {"external": 99}}) == 99
    # 历史 tokens_used 不可冒充 §F
    assert external_tokens_from_run_state({"tokens_used": 9999}) == 0


def test_sum_external_dedupes_alias_mirrors():
    st = {
        "architecture_design": {
            "tokens": 13582, "prompt": 7501, "completion": 6081, "route_external": 13582,
        },
        "canvas_node_2": {
            "tokens": 13582, "prompt": 7501, "completion": 6081, "route_external": 13582,
        },
        "architecture": {
            "tokens": 13582, "prompt": 7501, "completion": 6081, "route_external": 13582,
        },
        "requirement_analysis": {
            "tokens": 15755, "prompt": 9727, "completion": 6028, "route_external": 7305,
        },
    }
    assert sum_external_tokens_from_stage_map(st) == 13582 + 7305


def test_build_and_compare_baseline_receipt():
    r = build_external_baseline_receipt([100, 200, 300], label="before", team_id="default")
    assert r["n"] == 3
    assert r["baseline_external_tokens"] == 200
    assert r["soft_target_only"] is True
    after = build_external_baseline_receipt([90, 100, 110], label="after")
    cmp_ = compare_external_baselines(r, after)
    assert cmp_["ratio_after_over_baseline"] == 0.5
    assert cmp_["meets_p0_p1_50pct"] is True


def test_rollup_writes_budget_rollups_on_state():
    state: dict = {}
    led = BudgetLedger(route_class="external", rules=10, task=10, completion=30, total=50)
    rollup_ledger_to_stage_tokens(state, led, stage_key="eng")
    assert state["budget_rollups"]["external"] == 50
    assert state["stage_tokens"]["eng"]["route_external"] == 50
    assert external_tokens_from_run_state(state) == 50
