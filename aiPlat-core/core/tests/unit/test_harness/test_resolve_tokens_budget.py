"""tokens_budget 解析：续跑须抬到 env/config 较大值，且阶段合计可模糊对齐 skill 键。"""

from __future__ import annotations


def test_resolve_tokens_budget_prefers_env_over_stale_db(monkeypatch):
    from core.api.routers.pipeline_execution import (
        _BUILDER_TOKENS_FLOOR,
        _resolve_tokens_budget,
    )

    # 旧 shell 残留 100k 不得压过地板；更高的 config/env/state 仍取 max
    monkeypatch.setenv("AIPLAT_BUILDER_MAX_TOKENS", "100000")
    assert _resolve_tokens_budget({}, {"tokens_budget": 50000}) == _BUILDER_TOKENS_FLOOR
    assert _resolve_tokens_budget({"tokens_budget": 80000}, {"tokens_budget": 50000}) == _BUILDER_TOKENS_FLOOR
    assert _resolve_tokens_budget({"tokens_budget": 200000}, {"tokens_budget": 50000}) == _BUILDER_TOKENS_FLOOR
    monkeypatch.setenv("AIPLAT_BUILDER_MAX_TOKENS", "800000")
    assert _resolve_tokens_budget({}, {"tokens_budget": 50000}) == 800000
    assert _resolve_tokens_budget({"tokens_budget": 900000}, {}) == 900000


def test_ensure_tokens_budget_covers_usage_raises_when_fused():
    from core.api.routers.pipeline_execution import _ensure_tokens_budget_covers_usage

    state = {"tokens_used": 277_384, "tokens_budget": 100_000}
    out = _ensure_tokens_budget_covers_usage(state)
    assert out > 277_384
    assert state["tokens_budget"] == out
    assert state.get("_tokens_budget_auto_raised") is True


def test_ensure_tokens_budget_covers_usage_lifts_stale_100k_floor():
    from core.api.routers.pipeline_execution import (
        _BUILDER_TOKENS_FLOOR,
        _ensure_tokens_budget_covers_usage,
    )

    # 已用未超旧 100k，但仍应抬到工厂地板，避免 UI 显示 50k/100k 假顶
    state = {"tokens_used": 50_000, "tokens_budget": 100_000}
    assert _ensure_tokens_budget_covers_usage(state) == _BUILDER_TOKENS_FLOOR
    assert state["tokens_budget"] == _BUILDER_TOKENS_FLOOR


def test_ensure_tokens_budget_covers_usage_noop_when_ok():
    from core.api.routers.pipeline_execution import _ensure_tokens_budget_covers_usage

    state = {"tokens_used": 50_000, "tokens_budget": 500_000}
    assert _ensure_tokens_budget_covers_usage(state) == 500_000
    assert not state.get("_tokens_budget_auto_raised")


def test_sum_tokens_fuzzy_matches_skill_key():
    from core.api.routers.pipeline_execution import _sum_tokens_from_stage_map
    from types import SimpleNamespace

    state = {
        "tokens_used": 1000,
        "stage_tokens": {
            "app_page_generation": {"tokens": 28000},
            "agent_app": {"tokens": 20000},
        },
    }
    stages = [
        SimpleNamespace(
            id="canvas_node_3",
            output_artifact="agent_app",
            skill_name="agent_engineering",
            agent_id="ae",
        ),
        SimpleNamespace(
            id="canvas_node_4",
            output_artifact="frontend_pages",
            skill_name="app_page_generation",
            agent_id="fe",
        ),
    ]
    assert _sum_tokens_from_stage_map(state, stages) == 48000
