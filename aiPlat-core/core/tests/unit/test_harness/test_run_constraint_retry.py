"""run() 必须消化 _constraint_retry_pending，禁止 coverage 打回后空推进。"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest


def _engine_arch_then_ae():
    from core.harness.execution.pipeline_engine import PipelineEngine
    from core.schemas_builder import PipelineConfig, PipelineStageConfig

    stages = [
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
async def test_run_honors_constraint_retry_then_hitl(monkeypatch):
    """coverage 打回 pop architecture 后，run() 必须同阶段重跑并 HITL，不得跳到 AE。"""
    eng = _engine_arch_then_ae()
    skill_calls: List[str] = []
    arch_attempts = {"n": 0}

    async def _fake_skill(stage, state):  # type: ignore[no-untyped-def]
        skill_calls.append(stage.id)
        st = dict(state)
        if stage.id == "canvas_node_2":
            arch_attempts["n"] += 1
            if arch_attempts["n"] == 1:
                # 模拟 upstream_coverage_retry：pop 产物 + 请求同阶段重跑
                st.pop("architecture", None)
                st["phase"] = "executing"
                st["_constraint_retry_pending"] = True
                st["_last_action_reason"] = "upstream_coverage_retry"
                return st
            st["architecture"] = {"raw_output": "arch-ok", "nodes": []}
            st["phase"] = "paused"
            st["_hitl_stage_id"] = stage.id
            st["_hitl_output_artifact"] = "architecture"
            st.pop("_constraint_retry_pending", None)
            return st
        st["agent_app"] = {"raw_output": "## FILE: app.py\nprint(1)"}
        st["phase"] = "executing"
        return st

    async def _fake_wait() -> None:
        eng._reject_feedback = ""
        eng._state["phase"] = "executing"
        eng._state["_hitl_stage_id"] = ""
        eng._state["_hitl_output_artifact"] = ""
        eng._state.pop("_reject_feedback", None)

    eng._run_stage_skill = _fake_skill  # type: ignore[method-assign]
    eng._wait_for_hitl = _fake_wait  # type: ignore[method-assign]
    monkeypatch.setattr(
        "core.harness.execution.pipeline_orchestrate.register_pipeline",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.harness.execution.pipeline_orchestrate.unregister_pipeline",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.harness.execution.stage_handoff.gate_check",
        lambda *_a, **_k: {"ok": True, "skipped": True},
    )
    monkeypatch.setattr(
        "core.harness.execution.stage_handoff.write_stage_handoff",
        lambda *_a, **_k: None,
    )

    await asyncio.wait_for(
        eng.run(
            "proj_retry",
            {
                "project_id": "proj_retry",
                "session_id": "run_retry",
                "phase": "executing",
                "prd": {"raw_output": "prd"},
            },
        ),
        timeout=3.0,
    )

    assert arch_attempts["n"] == 2, skill_calls
    assert skill_calls[0] == "canvas_node_2"
    assert skill_calls[1] == "canvas_node_2"  # constraint retry 同阶段重跑
    assert "canvas_node_3" in skill_calls
    assert eng._state.get("architecture", {}).get("raw_output") == "arch-ok"
    assert eng._state.get("agent_app")
    assert eng._state.get("phase") == "done"


@pytest.mark.asyncio
async def test_run_refuse_advance_when_hitl_artifact_missing(monkeypatch):
    """HITL 阶段产物被 pop 且未重跑成功时，禁止空推进到下一阶段。"""
    eng = _engine_arch_then_ae()
    skill_calls: List[str] = []

    async def _fake_skill(stage, state):  # type: ignore[no-untyped-def]
        skill_calls.append(stage.id)
        st = dict(state)
        # 打回后 pending 被吞掉但产物仍缺失（模拟重试逻辑失效）
        st.pop("architecture", None)
        st["phase"] = "executing"
        st.pop("_constraint_retry_pending", None)
        return st

    eng._run_stage_skill = _fake_skill  # type: ignore[method-assign]
    monkeypatch.setattr(
        "core.harness.execution.pipeline_orchestrate.register_pipeline",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.harness.execution.pipeline_orchestrate.unregister_pipeline",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.harness.execution.stage_handoff.gate_check",
        lambda *_a, **_k: {"ok": True, "skipped": True},
    )
    monkeypatch.setattr(
        "core.harness.execution.stage_handoff.write_stage_handoff",
        lambda *_a, **_k: None,
    )

    await asyncio.wait_for(
        eng.run(
            "proj_missing",
            {
                "project_id": "proj_missing",
                "session_id": "run_missing",
                "phase": "executing",
                "prd": {"raw_output": "prd"},
            },
        ),
        timeout=3.0,
    )

    assert skill_calls == ["canvas_node_2"], skill_calls
    assert str(eng._state.get("phase") or "") == "failed"
    assert "architecture" in str(eng._state.get("error") or "")
    assert eng._state.get("_last_action_reason") == "missing_artifact_after_stage"


@pytest.mark.asyncio
async def test_exec_single_stage_constraint_retry_exhausted_fail_closed(monkeypatch):
    """_exec_single_stage 打回次数用尽仍 pending → fail-closed。"""
    from core.harness.execution.pipeline_engine import PipelineEngine
    from core.harness.execution.phase import PipelinePhase
    from core.schemas_builder import PipelineConfig, PipelineStageConfig

    stage = PipelineStageConfig(
        id="s_arch",
        agent_id="architect_agent",
        skill_name="architecture_design",
        output_artifact="architecture",
        hitl=True,
    )
    eng = PipelineEngine(
        config=PipelineConfig(stages=[stage], max_tokens_per_run=10000),
        model=SimpleNamespace(),
    )
    monkeypatch.setenv("AIPLAT_MAX_CONSTRAINT_RETRIES", "1")

    async def _fake_dispatch(_stage, state):  # type: ignore[no-untyped-def]
        st = dict(state)
        st.pop("architecture", None)
        st["_constraint_retry_pending"] = True
        st["phase"] = PipelinePhase.EXECUTING
        return st

    eng._dispatch_execute = _fake_dispatch  # type: ignore[method-assign]
    eng._evaluate_stage_health = lambda *_a, **_k: asyncio.sleep(0)  # type: ignore[method-assign]
    monkeypatch.setattr(
        "core.harness.execution.pipeline_orchestrate.get_event_bus",
        lambda: SimpleNamespace(emit=lambda *a, **k: None),
    )

    out, _stop = await eng._exec_single_stage(
        stage, 0, {"session_id": "x", "phase": "executing", "prd": {"raw_output": "p"}}
    )
    # FAILED 路径返回 stop=True（与既有 phase_failed 早退一致），调用方不得当 HITL 审批
    assert out.get("phase") == PipelinePhase.FAILED
    assert out.get("_last_action_reason") == "constraint_retry_exhausted"
    assert not out.get("architecture")
