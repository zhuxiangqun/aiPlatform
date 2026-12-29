"""generation_protocol — P1 completion budget / gap_fill / fingerprint skip."""

from types import SimpleNamespace

from core.harness.execution.generation_protocol import (
    DEFAULT_MAX_COMPLETION_TOKENS,
    DEFAULT_MAX_COMPLETION_TOKENS_WRITE,
    DEFAULT_MAX_GENERATION_CHUNKS,
    build_chunk_prompt_suffix,
    build_gap_fill_feedback,
    gap_fill_slice,
    merge_generation_chunks,
    record_worksurface_fingerprint,
    resolve_chunk_completion_tokens,
    resolve_generation_chunks,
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
    # 工厂逻辑名并入已有 code_gen；选模质量修 llm_profile.code_gen，不开第二 purpose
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


def test_resolve_generation_chunks_defaults_and_clamp():
    assert resolve_generation_chunks(SimpleNamespace()) == 1
    assert resolve_generation_chunks(SimpleNamespace(generation_chunks=1)) == 1
    assert resolve_generation_chunks(SimpleNamespace(generation_chunks=2)) == 2
    assert resolve_generation_chunks(SimpleNamespace(generation_chunks=99)) == DEFAULT_MAX_GENERATION_CHUNKS
    assert resolve_generation_chunks(SimpleNamespace(generation_chunks="nope")) == 1
    gate = SimpleNamespace(generation_chunks=None, quality_gate={"generation_chunks": 3})
    assert resolve_generation_chunks(gate) == 3


def test_chunk_tokens_and_merge_and_suffix():
    stage = SimpleNamespace(max_completion_tokens=8000, generation_chunks=2)
    n = resolve_generation_chunks(stage)
    assert n == 2
    assert resolve_chunk_completion_tokens(stage, n) == 4000
    assert build_chunk_prompt_suffix(1, 1) == ""
    s1 = build_chunk_prompt_suffix(1, 2)
    assert "generation_chunk 1/2" in s1
    s2 = build_chunk_prompt_suffix(2, 2, prior_tail="## FILE: a.py\nprint(1)\n")
    assert "generation_chunk 2/2" in s2
    assert "a.py" in s2
    assert merge_generation_chunks(["a", "", "  b  "]) == "a\n\nb"
    assert merge_generation_chunks(["", None]) == ""
