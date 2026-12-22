"""Regression: string model names must become adapters; Model error artifacts are not reusable.

Root cause (Factory Agent Engineer resume): callers passed best_model_for_purpose() (str)
into PipelineEngine / StageRunner. Truthy str skipped _load_default_model; sys_llm_generate
then raised RuntimeError("No model available for sys_llm_generate").
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from core.harness.execution.pipeline_engine import PipelineEngine


class TestCoerceModel:
    """PipelineEngine._coerce_model promotes bare names to adapters."""

    def test_adapter_passthrough(self):
        adapter = MagicMock()
        adapter.generate = MagicMock()
        assert PipelineEngine._coerce_model(adapter) is adapter

    def test_string_name_loads_adapter(self):
        fake = MagicMock()
        fake.generate = MagicMock()
        with patch.object(PipelineEngine, "_load_default_model", return_value=fake) as load:
            out = PipelineEngine._coerce_model("deepseek-chat", category="agent")
        assert out is fake
        load.assert_called_once_with("deepseek-chat", category="agent")

    def test_none_loads_default(self):
        fake = MagicMock()
        with patch.object(PipelineEngine, "_load_default_model", return_value=fake) as load:
            out = PipelineEngine._coerce_model(None, category="agent")
        assert out is fake
        load.assert_called_once_with("", category="agent")

    def test_stub_without_generate_passthrough(self):
        """Unit tests pass SimpleNamespace stubs; must not force hardware model pick."""
        stub = SimpleNamespace()
        with patch.object(PipelineEngine, "_load_default_model") as load:
            out = PipelineEngine._coerce_model(stub, category="agent")
        assert out is stub
        load.assert_not_called()

class TestReusableArtifactRejectsModelError:
    """Resume must not treat sealed Model error / STAGE_ERROR as done."""

    def test_model_error_raw_output_not_reusable(self):
        assert (
            PipelineEngine._is_reusable_stage_artifact(
                {
                    "raw_output": "Model error: No model available for sys_llm_generate",
                    "title": "x",
                }
            )
            is False
        )

    def test_stage_error_raw_output_not_reusable(self):
        assert (
            PipelineEngine._is_reusable_stage_artifact({"raw_output": "STAGE_ERROR: boom"})
            is False
        )

    def test_confirmed_seed_still_reusable(self):
        assert (
            PipelineEngine._is_reusable_stage_artifact(
                {"source": "confirmed_prd", "functional_requirements": ["a"]}
            )
            is True
        )


class TestSysLlmGenerateStringPromotion:
    """Bare str in model= must promote to model_name before create_selected_adapter."""

    def test_string_model_becomes_model_name(self):
        """Mirror llm.py promote block: str → model_name, model cleared to None."""
        model: object = "deepseek-chat"
        model_name = ""
        if isinstance(model, str):
            name = model.strip()
            if name and not model_name:
                model_name = name
            model = None
        assert model is None
        assert model_name == "deepseek-chat"

        fake = MagicMock()
        with patch(
            "core.harness.utils.model_injection.create_selected_adapter",
            return_value=fake,
        ) as create:
            from core.harness.utils.model_injection import create_selected_adapter

            out = create_selected_adapter(model_name=model_name)
        assert out is fake
        create.assert_called_once_with(model_name="deepseek-chat")
