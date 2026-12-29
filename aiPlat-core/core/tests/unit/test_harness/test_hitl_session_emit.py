"""default-path：HITL audit 写入 pipeline_hitl Session 事件。"""

from __future__ import annotations

import os
from types import SimpleNamespace


def test_audit_hitl_emits_pipeline_hitl(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()

    from core.harness.execution.session_events import get_events
    from core.harness.execution.pipeline_engine import PipelineEngine
    from core.schemas_builder import PipelineConfig, PipelineStageConfig

    sid = "sess_hitl_emit"
    rid = "run_hitl_emit"
    store.create_run(rid, sid, total_stages=1)

    cfg = PipelineConfig(
        stages=[
            PipelineStageConfig(
                id="s1",
                agent_id="generic_agent",
                skill_name="noop",
                output_artifact="art1",
            )
        ],
        max_tokens_per_run=10000,
    )
    eng = PipelineEngine(config=cfg, model=SimpleNamespace())
    state = {
        "project_id": sid,
        "session_id": rid,
        "run_id": rid,
        "_hitl_stage_id": "s1",
    }
    eng._audit_hitl(state, "hitl_approved", actor="tester", detail="ok")
    evs = get_events(sid)
    assert any(getattr(e, "event_type", "") == "pipeline_hitl" for e in (evs or []))
    assert any(
        (getattr(e, "payload", None) or {}).get("action") == "hitl_approved"
        for e in (evs or [])
    )


def test_invalidate_downstream_keeps_reject_feedback(tmp_path, monkeypatch):
    """驳回后 invalidate 不得清掉 _reject_feedback，否则重跑 prompt 无意见。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    from core.harness.execution.pipeline_engine import PipelineEngine
    from core.schemas_builder import PipelineConfig, PipelineStageConfig

    cfg = PipelineConfig(
        stages=[
            PipelineStageConfig(
                id="s1",
                agent_id="a1",
                skill_name="noop",
                output_artifact="architecture",
            ),
            PipelineStageConfig(
                id="s2",
                agent_id="a2",
                skill_name="noop",
                output_artifact="code",
            ),
        ],
        max_tokens_per_run=10000,
    )
    eng = PipelineEngine(config=cfg, model=SimpleNamespace())
    fb = "MUST fix — cover FR-001 video source"
    eng._reject_feedback = fb
    eng._state = {
        "architecture": {"raw_output": "old arch"},
        "code": {"raw_output": "old code"},
        "_reject_feedback": fb,
        "_progress": {"pct": 40},
    }
    eng._invalidate_downstream(0)
    assert eng._state.get("architecture") is None
    assert eng._state.get("code") is None
    assert eng._state.get("_reject_feedback") == fb
    assert eng._reject_feedback == fb
