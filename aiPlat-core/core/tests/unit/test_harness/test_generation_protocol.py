"""generation_protocol — P1 completion budget / gap_fill / fingerprint skip."""

from types import SimpleNamespace

from core.harness.execution.generation_protocol import (
    DEFAULT_MAX_COMPLETION_TOKENS,
    DEFAULT_MAX_COMPLETION_TOKENS_WRITE,
    build_gap_fill_feedback,
    gap_fill_slice,
    record_worksurface_fingerprint,
    resolve_stage_max_completion_tokens,
    resolve_stage_purpose,
    try_fingerprint_skip,
)


def test_resolve_max_completion_defaults():
    assert resolve_stage_max_completion_tokens(SimpleNamespace()) == DEFAULT_MAX_COMPLETION_TOKENS
    assert (
        resolve_stage_max_completion_tokens(SimpleNamespace(uses_file_output=True))
        == DEFAULT_MAX_COMPLETION_TOKENS_WRITE
    )
    assert resolve_stage_max_completion_tokens(SimpleNamespace(max_completion_tokens=2048)) == 2048


def test_resolve_purpose_aliases_factory_names():
    assert resolve_stage_purpose(SimpleNamespace(skill_model_purpose="factory_codegen")) == "code_gen"
    assert resolve_stage_purpose(SimpleNamespace(uses_file_output=True)) == "code_gen"
    assert (
        resolve_stage_purpose(SimpleNamespace(skill_name="architecture_design"))
        == "skill_execution"
    )


def test_gap_fill_slice_and_feedback():
    items = list(range(10))
    rem, _ = gap_fill_slice(items, 4, max_per_call=3)
    assert rem == [4, 5, 6]
    fb = build_gap_fill_feedback(rem, covered=4, expected=10, attempt=2, max_attempts=5)
    assert "gap_fill" in fb
    assert "4/10" in fb or "covered 4/10" in fb


def test_fingerprint_skip_only_after_record():
    stage = SimpleNamespace(
        output_artifact="agent_app",
        input_artifacts=["prd"],
        fingerprint_skip=True,
        id="s1",
    )
    state = {
        "prd": {"raw_output": '{"title":"t","functional_requirements":[]}'},
        "agent_app": {"raw_output": "## FILE: a.py\nprint(1)\n"},
    }
    assert try_fingerprint_skip(state, stage) is False
    fp = record_worksurface_fingerprint(state, stage)
    assert fp
    assert try_fingerprint_skip(state, stage) is True
    # Change upstream → no skip
    state["prd"] = {"raw_output": '{"title":"changed","functional_requirements":[1]}'}
    assert try_fingerprint_skip(state, stage) is False
