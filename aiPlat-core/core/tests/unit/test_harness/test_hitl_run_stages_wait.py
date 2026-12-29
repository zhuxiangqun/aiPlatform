"""HITL：_run_stages_from 必须在暂停处等待，不得直接 return 导致误标 done。"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

import pytest


@pytest.mark.asyncio
async def test_run_stages_from_waits_on_hitl_then_continues(monkeypatch, tmp_path):
    """第二阶段 HITL 暂停后，approve 应推进第三阶段，而不是提前返回 paused。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))

    from core.harness.execution.pipeline_engine import PipelineEngine
    from core.schemas_builder import PipelineConfig, PipelineStageConfig

    stages = [
        PipelineStageConfig(
            id="s1",
            agent_id="a1",
            skill_name="noop",
            output_artifact="prd",
            hitl=False,
        ),
        PipelineStageConfig(
            id="s2",
            agent_id="a2",
            skill_name="noop",
            output_artifact="architecture",
            hitl=True,
        ),
        PipelineStageConfig(
            id="s3",
            agent_id="a3",
            skill_name="noop",
            output_artifact="code",
            hitl=False,
        ),
    ]
    eng = PipelineEngine(
        config=PipelineConfig(stages=stages, max_tokens_per_run=10000),
        model=SimpleNamespace(),
    )
    eng._state = {"project_id": "p1", "session_id": "run_1", "phase": "executing"}

    calls: List[str] = []

    async def _fake_exec(
        stage: PipelineStageConfig, idx: int, state: Dict[str, Any]
    ) -> Optional[Tuple[Dict[str, Any], bool]]:
        calls.append(stage.id)
        local = dict(state)
        local["_current_stage_idx"] = idx
        key = str(stage.output_artifact or stage.id)
        local[key] = {"raw_output": f"out-{stage.id}"}
        if getattr(stage, "hitl", False):
            local["phase"] = "paused"
            local["_hitl_stage_id"] = stage.id
            local["_hitl_output_artifact"] = key
            return local, True
        local["phase"] = "executing"
        return local, False

    eng._exec_single_stage = _fake_exec  # type: ignore[method-assign]

    async def _run_and_approve() -> Dict[str, Any]:
        task = asyncio.create_task(eng._run_stages_from(0, dict(eng._state)))
        # 等到 HITL 暂停
        for _ in range(50):
            await asyncio.sleep(0.02)
            if str(eng._state.get("phase") or "") == "paused":
                break
        assert eng._state.get("phase") == "paused"
        assert eng._state.get("_hitl_stage_id") == "s2"
        eng.approve("")
        return await asyncio.wait_for(task, timeout=2.0)

    out = await _run_and_approve()
    assert calls == ["s1", "s2", "s3"], calls
    assert out.get("phase") == "done"
    assert out.get("code", {}).get("raw_output") == "out-s3"
    assert out.get("_hitl_stage_id") in ("", None)
