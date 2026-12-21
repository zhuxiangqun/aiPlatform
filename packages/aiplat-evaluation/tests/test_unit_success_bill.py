"""单位成功任务账单样例（步骤 3）。"""
from __future__ import annotations

import pytest

from app.scoring.unit_success_bill import (
    build_unit_success_bill,
    demo_audits_with_retry,
    demo_success_flags,
)


def test_bill_requires_positive_rate(monkeypatch):
    monkeypatch.delenv("AIPLAT_EVAL_LLM_COST_PER_1K", raising=False)
    monkeypatch.delenv("AIPLAT_EVAL_LLM_COST_PER_1K_TOKENS", raising=False)
    with pytest.raises(ValueError, match="cost_pricing_unconfigured"):
        build_unit_success_bill(
            demo_audits_with_retry(),
            success_flags=demo_success_flags(),
            require_gate=True,
        )


def test_bill_spreads_retry_cost_into_success_denominator(monkeypatch):
    monkeypatch.setenv("AIPLAT_EVAL_LLM_COST_PER_1K", "0.002")
    bill = build_unit_success_bill(
        demo_audits_with_retry(),
        success_flags=demo_success_flags(),
        require_gate=True,
    )
    assert bill["accuracy_claim"] is False
    assert bill["cost_gate_eligible"] is True
    assert bill["n_success"] == 3
    # 0.01+0.02+0.03+0.04 = 0.1 / 3
    assert bill["cost_per_success"] == round(0.1 / 3, 6)
    assert bill["molecule"]["llm_audit_total"] == 0.1
    assert bill["molecule"]["tool_total"] == 0.0


def test_bill_optional_tool_and_hitl(monkeypatch):
    monkeypatch.setenv("AIPLAT_EVAL_LLM_COST_PER_1K", "0.002")
    bill = build_unit_success_bill(
        demo_audits_with_retry(),
        success_flags=demo_success_flags(),
        tool_costs=[0.01, 0.02],
        hitl_costs=[0.05],
        require_gate=True,
    )
    assert bill["molecule"]["tool_total"] == 0.03
    assert bill["molecule"]["hitl_total"] == 0.05
    assert bill["molecule"]["grand_total"] == round(0.1 + 0.03 + 0.05, 6)
    assert bill["cost_per_success"] == round((0.1 + 0.03 + 0.05) / 3, 6)
