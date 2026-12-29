"""StageRunner must copy AGENT preferred_language into LoopState.context."""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_stage_runner_propagates_preferred_language(monkeypatch):
    from core.harness.execution.langgraph.stage_runner import StageRunner
    from core.harness.interfaces.loop import LoopState

    captured: dict = {}

    class _FakeLoop:
        def __init__(self, *a, **k):
            pass

        async def run(self, loop_state: LoopState, config=None):
            captured["preferred"] = loop_state.context.get("_preferred_language")
            captured["user_task"] = loop_state.context.get("_user_task")

            class _Result:
                final_state = loop_state
                final_answer = "ok"
                success = True
                output = "ok"

            return _Result()

    monkeypatch.setattr(
        "core.harness.execution.langgraph.stage_runner.ReActLoop",
        _FakeLoop,
    )
    monkeypatch.setattr(
        "core.harness.utils.model_injection.best_model_for_purpose",
        lambda *_a, **_k: "stub-model",
    )

    class _Cfg:
        max_steps_per_stage = 3
        max_tokens_per_run = 100000
        stages = []

    runner = StageRunner(model=object(), tools=[], skills=[], pipeline_config=_Cfg())
    # StageRunner.run(prompt, state, stage=None, tools=None) — max_steps comes from config
    await runner.run(
        "ignored wrapper",
        {
            "session_id": "s1",
            "_run_id": "run-test",
            "_user_task": "生成报障列表页切片",
            "_preferred_language": "typescript",
            "_skill_delivery": "once",
            "_sys_prompt": "you are FE",
            "context": {"task": "生成报障列表页切片", "system_prompt": "you are FE"},
        },
    )
    assert captured.get("preferred") == "typescript"
    assert "报障" in str(captured.get("user_task") or "")


@pytest.mark.asyncio
async def test_stage_runner_uses_factory_codegen_purpose_and_disables_qr(monkeypatch):
    from core.harness.execution.langgraph.stage_runner import StageRunner
    from core.harness.interfaces.loop import LoopState
    from core.schemas_builder import PipelineStageConfig

    captured: dict = {}
    purposes: list = []

    class _FakeLoop:
        def __init__(self, *a, **k):
            pass

        async def run(self, loop_state: LoopState, config=None):
            captured["qr"] = loop_state.context.get("_enable_query_rewrite")
            captured["purpose"] = loop_state.context.get("_llm_purpose")

            class _Result:
                final_state = loop_state
                final_answer = "ok"
                success = True
                output = "ok"

            return _Result()

    def _bmp(purpose="chat", *a, **k):
        purposes.append(purpose)
        return "stub-model"

    monkeypatch.setattr(
        "core.harness.execution.langgraph.stage_runner.ReActLoop",
        _FakeLoop,
    )
    monkeypatch.setattr(
        "core.harness.utils.model_injection.best_model_for_purpose",
        _bmp,
    )

    class _Cfg:
        max_steps_per_stage = 3
        max_tokens_per_run = 100000
        stages = []

    runner = StageRunner(model=object(), tools=[], skills=[], pipeline_config=_Cfg())
    stage = PipelineStageConfig(
        id="ae",
        agent_id="agent_engineer",
        skill_name="agent_engineering",
        skill_model_purpose="factory_codegen",
        uses_file_output=True,
        enable_query_rewrite=True,
        output_artifact="agent_app",
    )
    await runner.run("build agent app", {"session_id": "s1"}, stage=stage)
    assert captured.get("qr") is False
    assert captured.get("purpose") == "code_gen"
    assert "code_gen" in purposes


def test_pipeline_stage_query_rewrite_defaults_off():
    from core.schemas_builder import PipelineStageConfig

    s = PipelineStageConfig(id="a", agent_id="x")
    assert s.enable_query_rewrite is False
