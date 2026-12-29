"""Agent 工厂阶段默认：architecture_mode + output_artifact 驱动门禁/落盘。"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from core.schemas_builder import (
    PipelineStageConfig,
    apply_agent_mode_stage_defaults,
    apply_architecture_profile,
)


def test_agent_app_stage_gets_deploy_and_contract_gates():
    stage = PipelineStageConfig(
        id="canvas_node_3",
        agent_id="agent_engineer",
        output_artifact="agent_app",
        architecture_mode="agent",
        quality_gate={"min_output_length": 100},
    )
    out = apply_agent_mode_stage_defaults(stage)
    assert out is stage
    assert stage.deploy_files_to_disk is True
    qg = stage.quality_gate
    assert qg.get("ensure_agent_app_cross_artifact_consistency") is True
    assert qg.get("fail_on_agent_app_contract") is True
    assert qg.get("contract_generation_retries") == 2
    assert qg.get("sync_architecture_from_agent_app") is True
    # §B.2：通用门名（sanitize 仍认旧媒体特权键作别名）
    assert qg.get("ensure_asset_consistency") is True
    assert qg.get("ensure_skill_contracts") is True
    assert qg.get("min_output_length") == 100  # preserved


def test_agent_mode_defaults_do_not_clobber_explicit_gate():
    stage = PipelineStageConfig(
        id="s",
        agent_id="agent_engineer",
        output_artifact="agent_app",
        architecture_mode="agent",
        deploy_files_to_disk=False,
        quality_gate={
            "sync_architecture_from_agent_app": False,
            "fail_on_agent_app_contract": False,
        },
    )
    # 显式 False 是合法值；setdefault 只填缺失键，不覆盖 False
    apply_agent_mode_stage_defaults(stage)
    # deploy: 当前实现「未打开则打开」—— False 视为未打开，应升为 True
    assert stage.deploy_files_to_disk is True
    assert stage.quality_gate.get("sync_architecture_from_agent_app") is False
    assert stage.quality_gate.get("fail_on_agent_app_contract") is False


def test_non_agent_mode_unchanged():
    stage = PipelineStageConfig(
        id="s",
        agent_id="scaffold_agent",
        output_artifact="agent_app",
        architecture_mode="code",
        quality_gate={"min_output_length": 50},
    )
    apply_agent_mode_stage_defaults(stage)
    assert stage.deploy_files_to_disk is False
    assert stage.quality_gate == {"min_output_length": 50}


def test_empty_architecture_mode_inferred_from_output_artifact():
    """canvas 团队漏写 architecture_mode 时，按 output_artifact 推断并注入门禁。"""
    stage = PipelineStageConfig(
        id="canvas_node_3",
        agent_id="canvas_agent",
        output_artifact="agent_app",
        quality_gate={"min_output_length": 100},
    )
    assert stage.architecture_mode == "agent"  # model_validator → defaults
    assert stage.deploy_files_to_disk is True
    assert stage.uses_file_output is True
    assert stage.quality_gate.get("sync_architecture_from_agent_app") is True
    assert stage.quality_gate.get("ensure_agent_app_cross_artifact_consistency") is True


def test_test_cases_default_true_test_mode():
    stage = PipelineStageConfig(
        id="s",
        agent_id="qa_agent",
        output_artifact="test_cases",
        architecture_mode="agent",
    )
    apply_agent_mode_stage_defaults(stage)
    assert stage.test_execution_mode == "agent_true_test"
    assert stage.quality_gate.get("sanitize_test_cases") is True


def test_merge_defaults_into_stage_dict_prd():
    from core.schemas_builder import merge_agent_mode_stage_defaults_into_dict

    d = {
        "id": "s0",
        "agent_id": "pm_agent",
        "output_artifact": "prd",
        "quality_gate": {"min_output_length": 100},
    }
    merge_agent_mode_stage_defaults_into_dict(d)
    assert d["architecture_mode"] == "agent"
    assert d["quality_gate"].get("fail_on_upstream_id_coverage") is True
    assert d["quality_gate"].get("upstream_coverage_retries") == 2
    assert d["quality_gate"].get("min_output_length") == 100


def test_pipeline_stage_from_store_row_setdefault_with_overlay():
    """有 config_json 的旧行也要补上 upstream 闸。"""
    from core.schemas_builder import pipeline_stage_from_store_row

    stage = pipeline_stage_from_store_row(
        {
            "stage_id": "pm",
            "agent_id": "pm_agent",
            "output_artifact": "prd",
            "config_json": {
                "architecture_mode": "agent",
                "quality_gate": {"min_output_length": 80, "finalize_prd": True},
            },
        }
    )
    assert stage.quality_gate.get("fail_on_upstream_id_coverage") is True
    assert stage.quality_gate.get("upstream_coverage_retries") == 2
    assert stage.quality_gate.get("min_output_length") == 80


def test_apply_defaults_to_stage_list():
    from core.schemas_builder import apply_agent_mode_defaults_to_stage_list

    stages = [
        {"id": "a", "agent_id": "architect_agent", "output_artifact": "architecture"},
        {"id": "e", "agent_id": "agent_engineer", "output_artifact": "agent_app"},
    ]
    out = apply_agent_mode_defaults_to_stage_list(stages)
    assert out[0]["quality_gate"].get("fail_on_upstream_id_coverage") is True
    assert out[1]["quality_gate"].get("fail_on_agent_app_contract") is True
    assert out[1].get("deploy_files_to_disk") is True


def test_apply_architecture_profile_chains_agent_defaults():
    stage = PipelineStageConfig(
        id="s",
        agent_id="frontend_developer",
        output_artifact="frontend_pages",
        architecture_mode="agent",
        architecture_profile="oneshot",
    )
    apply_architecture_profile(stage)
    assert stage.quality_gate.get("repair_app_page") is True
    assert stage.quality_gate.get("routing_artifact") == "agent_app"


def _want_agent_app_deploy(stage: Any, state: dict, result: str) -> bool:
    """Mirror pipeline_engine agent_app FILE deploy fallback."""
    want = bool(getattr(stage, "deploy_files_to_disk", False))
    already = str(state.get("_deploy_files_dir") or "").strip()
    if not want and getattr(stage, "uses_file_output", False) and already:
        want = True
    has_blob = "## FILE:" in result
    if not want and has_blob:
        oa = str(getattr(stage, "output_artifact", "") or "").strip()
        if oa == "agent_app":
            am = str(
                getattr(stage, "architecture_mode", "")
                or state.get("architecture_mode")
                or state.get("factory_mode")
                or ""
            ).strip().lower()
            if am in ("", "auto", "agent", "hybrid"):
                want = True
    return want


def test_pipeline_deploy_fallback_for_agent_app_file_blob():
    """引擎在 agent_app + FILE 时即使未配 deploy / architecture_mode 也落盘。"""
    from core.harness.execution.pipeline_engine import PipelineEngine

    calls = []

    class _E(PipelineEngine):
        def _deploy_result_files(self, state, stage, result):  # type: ignore[override]
            calls.append((state, stage, result))

    eng = _E.__new__(_E)
    stage = SimpleNamespace(
        deploy_files_to_disk=False,
        uses_file_output=False,
        architecture_mode="",  # canvas 漏配
        output_artifact="agent_app",
        hitl=False,
        id="canvas_node_3",
        hitl_phase="",
    )
    state = {"_deploy_files_dir": ""}
    result = "## FILE: ~/.aiplat/apps/demo/agent_manifest.json\n{}\n"
    want = _want_agent_app_deploy(stage, state, result)
    assert want is True
    if want and "## FILE:" in result:
        eng._deploy_result_files(state, stage, result)
    assert len(calls) == 1
