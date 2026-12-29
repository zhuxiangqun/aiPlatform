"""上游 id 覆盖生成契约（通用，非 agent_id）。"""

from __future__ import annotations

from types import SimpleNamespace

from core.harness.execution.upstream_id_coverage import (
    collect_upstream_id_coverage_gaps,
    format_upstream_coverage_feedback,
)


def test_format_upstream_coverage_feedback_prefix():
    text = format_upstream_coverage_feedback(
        ["确认基线 US「US-006」未在待审产物中出现"],
        attempt=1,
        max_attempts=2,
    )
    assert text.startswith("UPSTREAM_COVERAGE:")
    assert "US-006" in text
    assert "attempt 1/2" in text


def test_collect_gaps_when_baseline_us_missing():
    state = {
        "prd_data": {
            "title": "Demo",
            "functional_requirements": [{"id": "FR-001", "title": "上传"}],
            "user_stories": [
                {"id": "US-001", "story": "作为用户我想上传"},
                {"id": "US-006", "story": "作为用户我想看报告"},
            ],
        }
    }
    stage = SimpleNamespace(input_artifacts=["prd_data"], output_artifact="prd")
    artifact = {
        "raw_output": "## 功能需求\n### FR-001: 上传\n## 用户故事\n### US-001: 上传\n",
        "functional_requirements": [{"id": "FR-001", "title": "上传"}],
        "user_stories": [{"id": "US-001", "story": "上传"}],
    }
    gaps = collect_upstream_id_coverage_gaps(
        state, stage=stage, artifact=artifact, coverage_keys=["prd_data"]
    )
    assert gaps
    assert any("US-006" in g for g in gaps)


def test_collect_no_gaps_when_all_covered():
    state = {
        "prd_data": {
            "title": "Demo",
            "user_stories": [{"id": "US-006", "story": "报告"}],
            "functional_requirements": [{"id": "FR-001", "title": "A"}],
        }
    }
    artifact = {
        "raw_output": "FR-001 and US-006 covered",
        "functional_requirements": [{"id": "FR-001"}],
        "user_stories": [{"id": "US-006"}],
    }
    gaps = collect_upstream_id_coverage_gaps(
        state,
        stage=SimpleNamespace(input_artifacts=["prd_data"]),
        artifact=artifact,
        coverage_keys=["prd_data"],
    )
    assert gaps == []


def test_no_enforcement_without_baseline():
    state = {"prd_data": {}}
    gaps = collect_upstream_id_coverage_gaps(
        state,
        stage=SimpleNamespace(input_artifacts=["prd_data"]),
        artifact={"raw_output": "thin prd", "title": "x"},
        coverage_keys=["prd_data"],
    )
    assert gaps == []


def test_agent_mode_defaults_include_upstream_coverage():
    from core.schemas_builder import PipelineStageConfig, apply_agent_mode_stage_defaults

    pm = PipelineStageConfig(
        id="pm",
        agent_id="pm_agent",
        output_artifact="prd",
        architecture_mode="agent",
        quality_gate={"min_output_length": 100},
    )
    apply_agent_mode_stage_defaults(pm)
    assert pm.quality_gate.get("fail_on_upstream_id_coverage") is True
    assert pm.quality_gate.get("upstream_coverage_retries") == 2

    arch = PipelineStageConfig(
        id="arch",
        agent_id="architect_agent",
        output_artifact="architecture",
        architecture_mode="agent",
        quality_gate={},
    )
    apply_agent_mode_stage_defaults(arch)
    assert arch.quality_gate.get("fail_on_upstream_id_coverage") is True
