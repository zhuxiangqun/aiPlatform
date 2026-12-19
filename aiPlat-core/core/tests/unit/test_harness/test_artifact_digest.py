"""build_deterministic_digest — 0 LLM 工作面 + local_only 语义档。"""

import pytest

from core.harness.execution.artifact_digest import (
    build_deterministic_digest,
    digest_coverage_score,
    maybe_semantic_digest,
)


def test_build_deterministic_digest_structured():
    art = {
        "title": "Demo",
        "functional_requirements": ["a", "b"],
        "raw_output": "x" * 5000,
    }
    text = build_deterministic_digest("prd", art)
    assert "deterministic_digest" in text
    assert "Demo" in text
    assert "JIT" in text
    assert "x" * 5000 not in text


def test_build_deterministic_digest_empty():
    assert build_deterministic_digest("x", {}) == ""


def test_digest_coverage_low_on_prose_only():
    art = {"raw_output": "lorem ipsum " * 400}
    det = build_deterministic_digest("spec", art)
    assert digest_coverage_score(det, art) < 0.45


def test_digest_coverage_high_on_structured():
    art = {
        "title": "Demo",
        "functional_requirements": ["a"],
        "components": ["c1"],
        "raw_output": "x" * 100,
    }
    det = build_deterministic_digest("spec", art)
    assert digest_coverage_score(det, art) >= 0.45


@pytest.mark.asyncio
async def test_maybe_semantic_digest_skips_when_coverage_ok():
    art = {
        "title": "Demo",
        "functional_requirements": ["a"],
        "components": ["c1"],
    }
    det = build_deterministic_digest("spec", art)

    def boom(_prompt: str) -> str:
        raise AssertionError("must not call LLM when coverage is sufficient")

    out = await maybe_semantic_digest("spec", art, det_digest=det, generate_fn=boom)
    assert out == det


@pytest.mark.asyncio
async def test_maybe_semantic_digest_local_only_when_coverage_low():
    art = {"raw_output": "alpha beta gamma " * 500}
    det = build_deterministic_digest("spec", art)
    assert digest_coverage_score(det, art) < 0.45

    async def gen(_prompt: str) -> str:
        return "entities: n/a\ndecisions: none"

    out = await maybe_semantic_digest("spec", art, det_digest=det, generate_fn=gen)
    assert "semantic_digest local_only" in out
    assert "entities: n/a" in out
    assert "deterministic_digest" in out
