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


def test_sum_tokens_empty_stages_does_not_sum_alias_keys():
    """无 stages 时禁止把 prd/canvas/agent 镜像键全加（曾虚报 95k）。"""
    from core.api.routers.pipeline_execution import _sum_tokens_from_stage_map

    state = {
        "tokens_used": 22000,
        "stage_tokens": {
            "requirement_analysis": {"tokens": 15755},
            "canvas_node_1": {"tokens": 8450},
            "prd": {"tokens": 8450},
            "pm_agent": {"tokens": 8450},
            "architecture_design": {"tokens": 13582},
            "canvas_node_2": {"tokens": 13582},
            "architecture": {"tokens": 13582},
            "architect_agent": {"tokens": 13582},
        },
    }
    assert _sum_tokens_from_stage_map(state, []) == 22000
    assert _sum_tokens_from_stage_map(state, None) == 22000


def test_sum_tokens_takes_max_among_stage_aliases():
    from core.api.routers.pipeline_execution import _sum_tokens_from_stage_map
    from types import SimpleNamespace

    state = {
        "tokens_used": 95433,
        "stage_tokens": {
            "requirement_analysis": {"tokens": 15755},
            "canvas_node_1": {"tokens": 8450},
            "prd": {"tokens": 8450},
            "architecture_design": {"tokens": 13582},
            "canvas_node_2": {"tokens": 13582},
        },
    }
    stages = [
        SimpleNamespace(
            id="canvas_node_1",
            output_artifact="prd",
            skill_name="requirement_analysis",
            agent_id="pm_agent",
        ),
        SimpleNamespace(
            id="canvas_node_2",
            output_artifact="architecture",
            skill_name="architecture_design",
            agent_id="architect_agent",
        ),
    ]
    assert _sum_tokens_from_stage_map(state, stages) == 15755 + 13582


def test_sum_tokens_mixed_progress_rows_must_be_filtered_by_caller():
    """进度行（无 skill）若混进 stages，会把 prd/requirement_analysis 再计一遍。"""
    from core.api.routers.pipeline_execution import _sum_tokens_from_stage_map

    state = {
        "stage_tokens": {
            "requirement_analysis": {"tokens": 15755},
            "canvas_node_1": {"tokens": 8450},
            "prd": {"tokens": 8450},
            "architecture_design": {"tokens": 13582},
        },
    }
    # 模拟 load_stages_config 过滤前：配置行 + 进度行
    mixed = [
        {"stage_id": "canvas_node_1", "stage_idx": 0, "skill_name": "requirement_analysis",
         "output_artifact": "prd", "agent_id": "pm_agent"},
        {"stage_id": "canvas_node_2", "stage_idx": 1, "skill_name": "architecture_design",
         "output_artifact": "architecture", "agent_id": "architect_agent"},
        {"stage_id": "prd", "stage_idx": 0, "skill_name": "", "output_artifact": "", "agent_id": ""},
        {"stage_id": "requirement_analysis", "stage_idx": 0, "skill_name": "", "output_artifact": "", "agent_id": ""},
    ]
    inflated = _sum_tokens_from_stage_map(state, mixed)
    assert inflated > 15755 + 13582
    cfg_only = [r for r in mixed if str(r.get("skill_name") or "").strip()]
    assert _sum_tokens_from_stage_map(state, cfg_only) == 15755 + 13582
