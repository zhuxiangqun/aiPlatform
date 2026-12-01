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
