"""build_deterministic_digest — 0 LLM 工作面。"""

from core.harness.execution.artifact_digest import build_deterministic_digest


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
