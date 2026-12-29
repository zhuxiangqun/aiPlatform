"""_run_stages_from 遇 HITL 必须等待，禁止直接 return paused 导致 recovery 误标 done。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Dict, List
from unittest.mock import AsyncMock

import pytest


def _engine_two_hitl_stages():
    from core.harness.execution.pipeline_engine import PipelineEngine
    from core.schemas_builder import PipelineConfig, PipelineStageConfig

    stages = [
        PipelineStageConfig(
            id="canvas_node_1",
            agent_id="pm_agent",
            skill_name="requirement_analysis",
            output_artifact="prd",
            hitl=True,
        ),
        PipelineStageConfig(
            id="canvas_node_2",
            agent_id="architect_agent",
            skill_name="architecture_design",
            output_artifact="architecture",
            hitl=True,
        ),
        PipelineStageConfig(
            id="canvas_node_3",
            agent_id="agent_engineer",
            skill_name="agent_engineering",
            output_artifact="agent_app",
            hitl=False,
        ),
    ]
    cfg = PipelineConfig(stages=stages, max_tokens_per_run=100000)
    eng = PipelineEngine(config=cfg, model=SimpleNamespace())
    eng._persist_callback = lambda _s: None
    return eng


@pytest.mark.asyncio
async def test_run_stages_from_waits_on_hitl_then_continues_on_approve(monkeypatch):
    """架构师暂停后 approve 应推进下一阶段，而不是立刻返回 paused。"""
    eng = _engine_two_hitl_stages()
    calls: List[int] = []
    waits = {"n": 0}

    async def _fake_exec(stage, idx, state):  # type: ignore[no-untyped-def]
        calls.append(idx)
        st = dict(state)
        st["_current_stage_idx"] = idx
        key = stage.output_artifact
        st[key] = {"raw_output": f"out-{key}"}
        if getattr(stage, "hitl", False):
            st["phase"] = "paused"
            st["_hitl_stage_id"] = stage.id
            st["_hitl_output_artifact"] = key
            return st, True
        st["phase"] = "executing"
        return st, False

    async def _fake_wait() -> None:
        waits["n"] += 1
        # 第一次 wait：模拟用户审批通过
        eng._reject_feedback = ""
        eng._state["phase"] = "executing"
        eng._state["_hitl_stage_id"] = ""
        eng._state["_hitl_output_artifact"] = ""
        eng._state.pop("_reject_feedback", None)

    eng._exec_single_stage = AsyncMock(side_effect=_fake_exec)  # type: ignore[method-assign]
    eng._wait_for_hitl = AsyncMock(side_effect=_fake_wait)  # type: ignore[method-assign]
    monkeypatch.setattr(
        "core.harness.execution.pipeline_orchestrate.get_event_bus",
        lambda: SimpleNamespace(emit=lambda *a, **k: None),
    )

    state: Dict[str, Any] = {
        "phase": "executing",
        "session_id": "run_test_hitl",
        "project_id": "prj_test_hitl",
        "prd": {"raw_output": "already approved prd"},
        "_stage_canvas_node_1_done": True,
    }
    # 从架构师开始（模拟 PM 已批过）
    out = await eng._run_stages_from(1, state)

    assert waits["n"] >= 1, "HITL pause must call _wait_for_hitl"
    assert 1 in calls and 2 in calls, f"must run architect then engineer, got {calls}"
    assert str(out.get("phase")) == "done"
    assert out.get("architecture", {}).get("raw_output")
    assert out.get("agent_app", {}).get("raw_output")


@pytest.mark.asyncio
async def test_resume_from_hitl_does_not_mark_done_while_downstream_paused(monkeypatch):
    """recovery 路径：下游 HITL 暂停时不得写成 done + unregister。"""
    eng = _engine_two_hitl_stages()
    unregisters: List[str] = []

    async def _fake_wait() -> None:
        eng._reject_feedback = ""
        eng._state["phase"] = "executing"
        eng._state["_hitl_stage_id"] = ""
        eng._state["_hitl_output_artifact"] = ""

    async def _fake_run_from(start_idx, state):  # type: ignore[no-untyped-def]
        st = dict(state)
        # 模拟跑到架构师又暂停
        st["phase"] = "paused"
        st["_current_stage_idx"] = 1
        st["_hitl_stage_id"] = "canvas_node_2"
        st["_hitl_output_artifact"] = "architecture"
        eng._state = st
        # 真正的 _run_stages_from 会在内部 wait；这里用第二次 wait 模拟
        await eng._wait_for_hitl()
        # approve → 跑完
        st = dict(eng._state)
        st["phase"] = "done"
        st["_current_stage_idx"] = 2
        st["agent_app"] = {"raw_output": "ok"}
        eng._state = st
        return st

    eng._wait_for_hitl = AsyncMock(side_effect=_fake_wait)  # type: ignore[method-assign]
    eng._run_stages_from = AsyncMock(side_effect=_fake_run_from)  # type: ignore[method-assign]
    monkeypatch.setattr(
        "core.harness.execution.pipeline_orchestrate.unregister_pipeline",
        lambda pid: unregisters.append(str(pid)),
    )

    eng._state = {
        "phase": "paused",
        "project_id": "prj_x",
        "session_id": "run_x",
        "_current_stage_idx": 0,
        "_hitl_stage_id": "canvas_node_1",
        "_hitl_output_artifact": "prd",
        "prd": {"raw_output": "p"},
    }
    await eng._resume_from_hitl()
    assert str(eng._state.get("phase")) == "done"
    assert unregisters == ["prj_x"]
