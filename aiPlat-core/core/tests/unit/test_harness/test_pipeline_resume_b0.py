"""B0: resume_from_checkpoint 死路径修复 — 非小朱 / 通用 Pipeline 回归。

覆盖：
1. ``_load_pipeline_state`` 可从 PipelineRunStore 加载
2. ``resume_from_checkpoint`` 用 ``get_stages`` 定位续跑点并调用 ``_run_stages_from``
3. 磁盘 ``_final_state.json`` 回退路径
"""

from __future__ import annotations

import json
import os
from types import SimpleNamespace
from typing import Any, Dict, List
from unittest.mock import AsyncMock

import pytest


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


def _minimal_engine(stages: List[Any] | None = None):
    from core.harness.execution.pipeline_engine import PipelineEngine
    from core.schemas_builder import PipelineConfig, PipelineStageConfig

    if stages is None:
        stages = [
            PipelineStageConfig(
                id="s0",
                agent_id="generic_agent",
                skill_name="noop",
                output_artifact="art0",
            ),
            PipelineStageConfig(
                id="s1",
                agent_id="generic_agent",
                skill_name="noop",
                output_artifact="art1",
            ),
            PipelineStageConfig(
                id="s2",
                agent_id="generic_agent",
                skill_name="noop",
                output_artifact="art2",
            ),
        ]
    cfg = PipelineConfig(stages=stages, max_tokens_per_run=10000)
    return PipelineEngine(config=cfg, model=SimpleNamespace())


def test_load_pipeline_state_from_store(tmp_path):
    """非小朱：store 有 run + 已完成 stage → 能加载出 session/project 状态。"""
    store = _reset_store(tmp_path)
    run_id = "run_generic_b0"
    project_id = "proj_generic_b0"
    store.create_run(run_id, project_id, total_stages=3, tokens_budget=9000)
    store.upsert_stage(
        run_id, "s0", stage_idx=0, status="completed", artifact_key="art0",
        artifact_output='{"ok":true}',
    )
    store.upsert_stage(run_id, "s1", stage_idx=1, status="failed", error_message="boom")
    store.update_run_phase(run_id, "failed", error="boom")

    engine = _minimal_engine()
    state = engine._load_pipeline_state(project_id, run_id)
    assert state is not None
    assert state.get("session_id") == project_id
    assert state.get("_run_id") == run_id
    assert state.get("phase") == "failed"
    assert "art0" in state


@pytest.mark.asyncio
async def test_resume_from_checkpoint_continues_at_failed_stage(tmp_path):
    """resume_from_checkpoint：已完成 s0、失败 s1 → 从 idx=1 续跑。"""
    store = _reset_store(tmp_path)
    run_id = "run_resume_b0"
    project_id = "proj_resume_b0"
    store.create_run(run_id, project_id, total_stages=3)
    store.upsert_stage(run_id, "s0", stage_idx=0, status="completed")
    store.upsert_stage(
        run_id, "s1", stage_idx=1, status="failed", error_message="timeout"
    )
    store.upsert_stage(run_id, "s2", stage_idx=2, status="pending")
    store.update_run_phase(run_id, "failed", error="timeout")

    engine = _minimal_engine()
    captured: Dict[str, Any] = {}

    async def _fake_run(start_idx: int, state: Dict[str, Any]):
        captured["start_idx"] = start_idx
        captured["session_id"] = state.get("session_id")
        state = dict(state)
        state["phase"] = "done"
        state["_resumed_ok"] = True
        return state

    engine._run_stages_from = AsyncMock(side_effect=_fake_run)  # type: ignore[method-assign]

    out = await engine.resume_from_checkpoint(run_id, project_id)
    assert captured["start_idx"] == 1
    assert captured["session_id"] == project_id
    assert out.get("_resumed_ok") is True
    engine._run_stages_from.assert_awaited_once()


def test_load_pipeline_state_disk_fallback(tmp_path):
    """无 store 命中时，可读 output_dir/_final_state.json。"""
    project_id = "proj_disk_b0"
    out = tmp_path / "output" / project_id
    out.mkdir(parents=True)
    payload = {
        "session_id": project_id,
        "phase": "executing",
        "_current_stage_idx": 2,
        "art0": {"raw_output": "x"},
        "description": "disk-only resume fixture",
    }
    (out / "_final_state.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )

    engine = _minimal_engine()
    # 强制 output_root 落到 tmp
    engine._output_root = lambda sid, name="": str(out)  # type: ignore[method-assign]

    state = engine._load_pipeline_state(project_id, "missing_run")
    assert state is not None
    assert state.get("session_id") == project_id
    assert state.get("_current_stage_idx") == 2
    assert "art0" in state


def test_load_pipeline_state_missing_returns_none(tmp_path):
    _reset_store(tmp_path)
    engine = _minimal_engine()
    assert engine._load_pipeline_state("no_such_proj", "no_such_run") is None
