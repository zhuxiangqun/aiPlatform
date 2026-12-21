"""ReActLoop Phase-2 mixin MRO / method presence regression.

Guards against extracting a mixin file then forgetting to wire it into
``ReActLoop`` (seen with ReActLearningMixin before MRO fix).
"""
from __future__ import annotations

from core.harness.execution.loop import ReActLoop
from core.harness.execution.loop.react_acceptance import ReActAcceptanceMixin
from core.harness.execution.loop.react_catalog import ReActCatalogMixin
from core.harness.execution.loop.react_dispatch import ReActDispatchMixin
from core.harness.execution.loop.react_learning import ReActLearningMixin
from core.harness.execution.loop.react_routing import ReActRoutingMixin
from core.harness.execution.loop.react_step import ReActStepMixin
from core.harness.interfaces.loop import LoopConfig


REQUIRED_MIXINS = (
    ReActStepMixin,
    ReActDispatchMixin,
    ReActAcceptanceMixin,
    ReActLearningMixin,
    ReActCatalogMixin,
    ReActRoutingMixin,
)

REQUIRED_METHODS = (
    "step",
    "_act",
    "_observe",
    "_try_self_correct",
    "_commit_react_finish",
    "_eager_finalize_agent_row",
    "_acceptance_gate",
    "_done_verify_seal_reason",
    "_try_save_interaction",
    "_try_trigger_auto_learner",
    "_build_tools_desc",
    "_build_skills_desc",
    "_init_routing_id",
)


def test_react_loop_mro_includes_phase2_mixins():
    mro = ReActLoop.__mro__
    for mixin in REQUIRED_MIXINS:
        assert mixin in mro, f"{mixin.__name__} missing from ReActLoop MRO"


def test_react_loop_exposes_extracted_methods():
    loop = ReActLoop(config=LoopConfig(max_steps=1), model=None, tools=[], skills=[])
    for name in REQUIRED_METHODS:
        assert hasattr(loop, name), f"ReActLoop missing {name} (mixin unwired?)"


def test_pipeline_engine_mro_includes_phase2_mixins():
    from core.harness.execution.pipeline_engine import PipelineEngine
    from core.harness.execution.pipeline_orchestrate import PipelineOrchestrateMixin
    from core.harness.execution.pipeline_skill_runner import PipelineSkillRunnerMixin
    from core.harness.execution.pipeline_stage_core import PipelineStageCoreMixin
    from core.harness.execution.pipeline_healing import PipelineHealingMixin

    mro = PipelineEngine.__mro__
    for mixin in (
        PipelineOrchestrateMixin,
        PipelineSkillRunnerMixin,
        PipelineStageCoreMixin,
        PipelineHealingMixin,
    ):
        assert mixin in mro, f"{mixin.__name__} missing from PipelineEngine MRO"
    for name in ("run", "_run_stages_from", "_exec_single_stage", "_run_stage_skill"):
        assert hasattr(PipelineEngine, name), f"PipelineEngine missing {name}"
