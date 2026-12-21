"""成本单价未配置时 fail-closed（趋势吸收步骤 2.5）。"""
from __future__ import annotations

import pytest

from app.llm.client import (
    assert_cost_pricing_configured,
    cost_gate_eligible,
    estimate_cost,
    llm_cost_rate_configured,
    llm_cost_rate_per_1k,
)
from app.scoring.semantics import efficiency_dimension


def test_unconfigured_rate_is_not_gate_eligible(monkeypatch):
    monkeypatch.delenv("AIPLAT_EVAL_LLM_COST_PER_1K", raising=False)
    monkeypatch.delenv("AIPLAT_EVAL_LLM_COST_PER_1K_TOKENS", raising=False)
    assert llm_cost_rate_configured() is False
    assert llm_cost_rate_per_1k() == (0.0, False)
    assert cost_gate_eligible() is False
    assert estimate_cost(tokens_in=1000, tokens_out=0) == 0.0
    with pytest.raises(ValueError, match="cost_pricing_unconfigured"):
        assert_cost_pricing_configured()
    with pytest.raises(ValueError, match="cost_pricing_unconfigured"):
        estimate_cost(tokens_in=10, tokens_out=10, require_configured=True)


def test_explicit_zero_configured_but_not_positive_gate(monkeypatch):
    monkeypatch.setenv("AIPLAT_EVAL_LLM_COST_PER_1K", "0")
    assert llm_cost_rate_configured() is True
    assert cost_gate_eligible(require_positive_rate=True) is False
    assert cost_gate_eligible(require_positive_rate=False) is True


def test_positive_rate_gate_eligible(monkeypatch):
    monkeypatch.setenv("AIPLAT_EVAL_LLM_COST_PER_1K", "0.002")
    assert cost_gate_eligible() is True
    assert_cost_pricing_configured()
    assert estimate_cost(tokens_in=500, tokens_out=500) == 0.002


def test_efficiency_dimension_marks_gate_from_env(monkeypatch):
    monkeypatch.delenv("AIPLAT_EVAL_LLM_COST_PER_1K", raising=False)
    monkeypatch.delenv("AIPLAT_EVAL_LLM_COST_PER_1K_TOKENS", raising=False)
    dim = efficiency_dimension(
        [{"latency_ms": 10, "cost_estimate": 0.01}],
        success_flags=[True],
    )
    assert dim["cost_per_success"] == 0.01
    assert dim["cost_gate_eligible"] is False
    assert dim["accuracy_claim"] is False

    monkeypatch.setenv("AIPLAT_EVAL_LLM_COST_PER_1K", "0.01")
    dim2 = efficiency_dimension(
        [{"latency_ms": 10, "cost_estimate": 0.01, "cost_gate_eligible": True, "cost_rate_configured": True}],
        success_flags=[True],
    )
    assert dim2["cost_gate_eligible"] is True
