"""B-Hard：Session 金路径 — worker 死后仅凭 session_id 续跑；故障域可区分；HITL/graph 回归。

非目标：不启真实多进程；用「丢弃 engine 实例 + 新 engine」模拟 cattle worker。
"""

from __future__ import annotations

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


@pytest.mark.asyncio
async def test_b_hard_resume_session_id_only_after_worker_death(tmp_path, monkeypatch):
    """杀掉 worker 后：仅凭 session_id 调用 resume_session → 从下一 stage 续。

    模拟：worker-1 经门面写进度 + stage 完成；丢弃 engine；worker-2 新实例续跑。
    """
    store = _reset_store(tmp_path)
    session_id = "sess_bhard_kill"
    run_id = "run_bhard_kill"
    store.create_run(run_id, session_id, total_stages=3)
    store.upsert_stage(run_id, "s0", stage_idx=0, status="completed")
    store.upsert_stage(run_id, "s1", stage_idx=1, status="pending")
    store.upsert_stage(run_id, "s2", stage_idx=2, status="pending")
    store.update_run_phase(run_id, "failed", error="worker killed")

    from core.harness.execution.session_events import emit_session_event, get_events

    emit_session_event(
        session_id=session_id,
        run_id=run_id,
        event_type="pipeline_progress",
        stage_id="0",
        payload={
            "phase": "executing",
            "current_stage_idx": 0,
            "pass_rate": 0.3,
        },
    )
    emit_session_event(
        session_id=session_id,
        run_id=run_id,
        event_type="pipeline_failed",
        stage_id="1",
        payload={
            "phase": "failed",
            "current_stage_idx": 1,
            "error": "worker killed",
            "stall_domain": "llm",
        },
    )

    # 进度须经门面
    evs = get_events(session_id, include_non_progress=False)
    assert evs
    assert all(e.payload.get("emitted_via") == "session_events" for e in evs)

    captured: Dict[str, Any] = {}

    class _Worker2:
        async def resume_from_checkpoint(self, rid: str, sid: str = ""):
            # 真 engine 路径：新实例从 store 定位续跑点
            eng = _minimal_engine()

            async def _fake(start_idx: int, state: Dict[str, Any]):
                captured["start_idx"] = start_idx
                captured["session_id"] = state.get("session_id")
                captured["run_id"] = rid
                st = dict(state)
                st["phase"] = "done"
                st["_b_hard"] = True
                return st

            eng._run_stages_from = AsyncMock(side_effect=_fake)  # type: ignore[method-assign]
            return await eng.resume_from_checkpoint(rid, sid)

    monkeypatch.setattr(
        "core.api.core_facade.create_pipeline_engine",
        lambda config=None: _Worker2(),
    )

    from core.harness.execution.session_events import resume_session

    # 金路径：不传 run_id，仅 session_id
    out = await resume_session(session_id, config={})
    assert out.get("_b_hard") is True
    assert captured["session_id"] == session_id
    assert captured["run_id"] == run_id
    # s0 completed → resume at idx 1
    assert captured["start_idx"] == 1


def test_b_hard_stall_domains_distinguishable(tmp_path):
    """故障注入：llm / tool / policy 三域可从 session 事件区分。"""
    store = _reset_store(tmp_path)
    from core.harness.execution.session_events import (
        classify_session_stall,
        emit_session_event,
        stall_domain_for_error,
    )

    assert stall_domain_for_error("rate limit 429") == "llm"
    assert stall_domain_for_error("sys_tool_call ToolError timeout") == "tool"
    assert stall_domain_for_error("policy denied by guard") == "policy"

    cases = [
        ("sess_stall_llm", "run_llm", "model unavailable 503", "llm"),
        ("sess_stall_tool", "run_tool", "tool_call failed: ToolError", "tool"),
        ("sess_stall_policy", "run_pol", "policy denied content filter", "policy"),
    ]
    for sid, rid, err, expect in cases:
        store.create_run(rid, sid, total_stages=1)
        emit_session_event(
            session_id=sid,
            run_id=rid,
            event_type="pipeline_failed",
            payload={"phase": "failed", "error": err},
        )
        # emit 未强制写 stall_domain 时，classify 仍应从 error 推断
        assert classify_session_stall(sid) == expect, (sid, err)

    # 显式 stuck_at 优先
    store.create_run("run_explicit", "sess_explicit", total_stages=1)
    emit_session_event(
        session_id="sess_explicit",
        run_id="run_explicit",
        event_type="pipeline_failed",
        payload={"error": "ambiguous", "stuck_at": "tool"},
    )
    assert classify_session_stall("sess_explicit") == "tool"


@pytest.mark.asyncio
async def test_b_hard_hitl_pause_then_resume(tmp_path, monkeypatch):
    """HITL：pipeline_hitl 经门面落库后，新 worker resume 不破（续下一 stage）。"""
    store = _reset_store(tmp_path)
    session_id = "sess_hitl_bhard"
    run_id = "run_hitl_bhard"
    store.create_run(run_id, session_id, total_stages=2)
    store.upsert_stage(run_id, "s0", stage_idx=0, status="completed")
    store.upsert_stage(run_id, "s1", stage_idx=1, status="pending")
    store.atomic_update_phase_and_hitl(
        run_id,
        phase="review",
        current_stage_idx=0,
        hitl_stage_id="s0",
        hitl_phase_name="review",
    )

    from core.harness.execution.session_events import emit_session_event, get_events

    emit_session_event(
        session_id=session_id,
        run_id=run_id,
        event_type="pipeline_hitl",
        stage_id="s0",
        payload={"phase": "review", "current_stage_idx": 0},
    )
    hitl_evs = [e for e in get_events(session_id) if e.event_type == "pipeline_hitl"]
    assert hitl_evs
    assert hitl_evs[0].payload.get("emitted_via") == "session_events"

    captured: Dict[str, Any] = {}

    class _Eng:
        async def resume_from_checkpoint(self, rid: str, sid: str = ""):
            eng = _minimal_engine()

            async def _fake(start_idx: int, state: Dict[str, Any]):
                captured["start_idx"] = start_idx
                st = dict(state)
                st["phase"] = "done"
                return st

            eng._run_stages_from = AsyncMock(side_effect=_fake)  # type: ignore[method-assign]
            return await eng.resume_from_checkpoint(rid, sid)

    monkeypatch.setattr(
        "core.api.core_facade.create_pipeline_engine",
        lambda config=None: _Eng(),
    )

    from core.harness.execution.session_events import resume_session

    out = await resume_session(session_id, run_id=run_id, config={})
    assert out.get("phase") == "done"
    assert captured["start_idx"] == 1


@pytest.mark.asyncio
async def test_b_hard_graph_resume_regression():
    """graph resume 回归：既有 langgraph 续跑夹具仍通过。"""
    from core.tests.unit.test_harness.test_execution.test_langgraph_resume import (
        test_compiled_graph_can_resume_from_state_current_node,
    )

    await test_compiled_graph_can_resume_from_state_current_node()


def test_b_hard_persist_callback_injects_stall_domain(tmp_path):
    """persist 回调失败路径写入 stall_domain（经门面）。"""
    store = _reset_store(tmp_path)
    store.create_run("run_cb_stall", "sess_cb_stall", total_stages=1)
    from core.api.routers.pipeline_execution import _make_store_callback
    from core.harness.execution.session_events import classify_session_stall

    cb = _make_store_callback("run_cb_stall", store)
    cb(
        {
            "session_id": "sess_cb_stall",
            "phase": "failed",
            "_current_stage_idx": 0,
            "pass_rate": 0.0,
            "error_message": "rate limit 429 too many requests",
        }
    )
    assert classify_session_stall("sess_cb_stall") == "llm"
    evs = store.list_run_events("run_cb_stall")
    assert any(
        (e.get("payload") or {}).get("stall_domain") == "llm"
        and (e.get("payload") or {}).get("emitted_via") == "session_events"
        for e in evs
    )
