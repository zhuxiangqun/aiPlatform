"""任意团队阶段自动接线单测（无业务 team_id / agent 名硬编码断言）。"""

from __future__ import annotations

from core.harness.execution.team_stage_wiring import (
    auto_wire_team_stages,
    diff_team_stage_wiring,
)


def _contracts():
    return {
        "a": {
            "input_artifacts": ["baseline_x"],
            "depends_on": [],
            "output_artifact": "out_a",
        },
        "b": {
            "input_artifacts": ["out_a"],
            "depends_on": ["out_a"],
            "output_artifact": "out_b",
        },
        "c": {
            "input_artifacts": [],
            "depends_on": [],
            "output_artifact": "out_c",
        },
    }


def test_auto_wire_merges_declared_and_prior_outputs():
    """首阶段保留 Agent 声明基线；后续并入全部前序产出。"""
    contracts = _contracts()

    def resolve(aid: str):
        return contracts.get(aid, {"input_artifacts": [], "depends_on": [], "output_artifact": ""})

    stages = [
        {"agent_id": "a", "order": 0, "input_artifacts": [], "output_artifact": ""},
        {"agent_id": "b", "order": 1, "input_artifacts": [], "output_artifact": ""},
        {"agent_id": "c", "order": 2, "input_artifacts": [], "output_artifact": ""},
    ]
    auto_wire_team_stages(stages, resolve_contract=resolve)
    assert stages[0]["output_artifact"] == "out_a"
    assert stages[0]["input_artifacts"] == ["baseline_x"]
    assert stages[1]["output_artifact"] == "out_b"
    assert stages[1]["input_artifacts"] == ["out_a"]
    assert stages[2]["output_artifact"] == "out_c"
    assert stages[2]["input_artifacts"] == ["out_a", "out_b"]


def test_auto_wire_idempotent():
    """重复接线结果稳定。"""
    contracts = _contracts()

    def resolve(aid: str):
        return contracts.get(aid, {"input_artifacts": [], "depends_on": [], "output_artifact": ""})

    stages = [
        {"agent_id": "a", "input_artifacts": [], "output_artifact": ""},
        {"agent_id": "b", "input_artifacts": [], "output_artifact": ""},
    ]
    auto_wire_team_stages(stages, resolve_contract=resolve)
    snap = [dict(s) for s in stages]
    auto_wire_team_stages(stages, resolve_contract=resolve)
    assert stages == snap


def test_diff_team_stage_wiring_reports_changes_without_mutating():
    """diff 不改入参，只报告 before/after。"""
    contracts = _contracts()

    def resolve(aid: str):
        return contracts.get(aid, {"input_artifacts": [], "depends_on": [], "output_artifact": ""})

    stages = [
        {"agent_id": "a", "input_artifacts": [], "output_artifact": "out_a"},
        {"agent_id": "b", "input_artifacts": [], "output_artifact": "out_b"},
    ]
    before = [dict(s) for s in stages]
    diffs = diff_team_stage_wiring(stages, resolve_contract=resolve)
    assert stages == before
    assert len(diffs) >= 1
    assert diffs[0]["agent_id"] in ("a", "b")
    assert "before" in diffs[0] and "after" in diffs[0]


def test_resolve_stages_dialog_uses_auto_wire():
    """对话组装草稿走同一接线 SSOT。"""
    from core.apps.builder.service.team_create_dialog import _resolve_stages

    agents = [
        {
            "agent_id": "a",
            "display_name": "A",
            "output_artifact": "out_a",
            "input_artifacts": ["baseline_x"],
            "depends_on": [],
            "phase": "p1",
            "category": "x",
            "description": "da",
        },
        {
            "agent_id": "b",
            "display_name": "B",
            "output_artifact": "out_b",
            "input_artifacts": ["out_a"],
            "depends_on": ["out_a"],
            "phase": "p2",
            "category": "x",
            "description": "db",
        },
    ]
    stages = _resolve_stages(["a", "b"], agents)
    assert stages[0]["input_artifacts"] == ["baseline_x"]
    assert stages[1]["input_artifacts"] == ["out_a"]
