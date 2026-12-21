"""单位成功任务账单样例（趋势 4 吸收 · 步骤 3）。

职责：在单价已配置前提下，把含失败重试的 LLM audit（+ 可选工具/HITL）
聚合成 ``cost_per_success`` 样例回执。
非目标：接入 Dashboard；替代 Factory ``record_stage_tokens``；宣称 accuracy。
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional

from app.llm.client import assert_cost_pricing_configured, cost_gate_eligible, llm_cost_rate_per_1k
from app.scoring.semantics import efficiency_dimension


def build_unit_success_bill(
    audits: Optional[Iterable[Mapping[str, Any]]] = None,
    *,
    success_flags: Optional[Iterable[bool]] = None,
    tool_costs: Optional[Iterable[float]] = None,
    hitl_costs: Optional[Iterable[float]] = None,
    require_gate: bool = True,
) -> Dict[str, Any]:
    """聚合单位成功任务账单样例。

    Args:
        audits: LLM audit 行（含失败重试）；``cost_estimate`` 已摊入分子。
        success_flags: 与 audit 对齐的成功标记；失败行成本仍计入分子。
        tool_costs: 可选工具费列表（经营目标态开关；默认不计）。
        hitl_costs: 可选人工复核费列表（同上）。
        require_gate: True 时未配置正单价则 raise（fail-closed）。

    Returns:
        样例回执：``cost_per_success`` / 分子分解 / ``cost_gate_eligible`` /
        ``accuracy_claim=false``。

    Raises:
        ValueError: ``require_gate`` 且单价未配置或非正。
    """
    if require_gate:
        assert_cost_pricing_configured(require_positive_rate=True)

    rate, configured = llm_cost_rate_per_1k()
    eff = efficiency_dimension(audits, success_flags=success_flags)
    llm_total = float(eff.get("cost_total_estimate") or 0.0)
    tool_list = [float(x) for x in (tool_costs or ()) if x is not None]
    hitl_list = [float(x) for x in (hitl_costs or ()) if x is not None]
    tool_total = round(sum(tool_list), 6)
    hitl_total = round(sum(hitl_list), 6)
    n_success = int(eff.get("n_success") or 0)
    grand = round(llm_total + tool_total + hitl_total, 6)
    cps = round(grand / n_success, 6) if n_success > 0 else None
    gate_ok = bool(eff.get("cost_gate_eligible")) and cost_gate_eligible()
    return {
        "schema": "eval.billing.unit_success.v0",
        "accuracy_claim": False,
        "cost_rate_per_1k": rate,
        "cost_rate_configured": configured,
        "cost_gate_eligible": gate_ok,
        "n_total": eff.get("n_total"),
        "n_success": n_success,
        "molecule": {
            "llm_audit_total": llm_total,
            "tool_total": tool_total,
            "hitl_total": hitl_total,
            "grand_total": grand,
            "note": (
                "LLM 含失败重试 audit；tool/hitl 仅当调用方显式传入才计入 "
                "（As-Is 默认仅 LLM）"
            ),
        },
        "cost_per_success": cps,
        "efficiency_dimension": eff,
        "note": (
            "样例回执 ≠ Dashboard 接线；升格 wired_closed_loop 须有门禁消费方 "
            "（见 docs/a3/COST_PER_SUCCESS.md）"
        ),
    }


def demo_audits_with_retry() -> List[Dict[str, Any]]:
    """固定样例：3 成功 + 1 失败重试（成本已摊入成功分母）。

    Returns:
        4 条 audit；配合 ``demo_success_flags`` 使用。
    """
    return [
        {"latency_ms": 10, "cost_estimate": 0.01, "tokens_in": 100, "tokens_out": 100},
        {"latency_ms": 20, "cost_estimate": 0.02, "tokens_in": 200, "tokens_out": 200},
        {"latency_ms": 100, "cost_estimate": 0.03, "tokens_in": 300, "tokens_out": 300},
        {"latency_ms": 40, "cost_estimate": 0.04, "tokens_in": 400, "tokens_out": 400},
    ]


def demo_success_flags() -> List[bool]:
    """与 ``demo_audits_with_retry`` 对齐：末行失败。

    Returns:
        ``[True, True, True, False]``。
    """
    return [True, True, True, False]
