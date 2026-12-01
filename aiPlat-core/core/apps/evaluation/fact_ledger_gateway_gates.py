"""Fact Ledger Gateway 契约门与 F.1 信封（自 knowledge_pipeline/fact_ledger 剥离）。

职责：N06 Gateway 响应校验、统一路由轴、N21→F.1 信封、统一 Gateway 门槛门。
非目标：不持有 FactLedger 存储核；不宣称 N06 certified。

Canonical：apps/evaluation；harness fact_ledger 再导出以兼容。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


_GATEWAY_REQUIRED = (
    "answer",
    "citations",
    "route_plan",
    "route_reason",
    "confidence",
    "confidence_factors",
    "partial",
    "degraded",
    "abstained",
    "conflicts",
)
_GATEWAY_CONFIDENCE = frozenset({"high", "medium", "low"})
_GATEWAY_FACTOR_KEYS = (
    "evidence_coverage",
    "source_authority",
    "conflict",
    "coverage",
    "freshness",
)


def validate_gateway_response(response: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """校验附录 F 查询响应最小契约（N06）；不宣称全量 Gateway。

    Args:
        response: ``query_facts_gateway`` 形状的响应。

    Returns:
        ``{ok, errors, certified=False, n06_full_conformance=False}``。
    """
    r = dict(response or {})
    errors: List[str] = []
    for key in _GATEWAY_REQUIRED:
        if key not in r:
            errors.append(f"missing:{key}")
    plan = r.get("route_plan")
    if not isinstance(plan, list) or not plan:
        errors.append("route_plan_min_items")
    if not str(r.get("route_reason") or "").strip():
        errors.append("route_reason_required")
    conf = r.get("confidence")
    if conf not in _GATEWAY_CONFIDENCE:
        errors.append("invalid_confidence")
    factors = r.get("confidence_factors")
    if not isinstance(factors, dict):
        errors.append("confidence_factors_required")
    else:
        for fk in _GATEWAY_FACTOR_KEYS:
            if fk not in factors:
                errors.append(f"missing_factor:{fk}")
    if r.get("abstained") is True:
        cits = r.get("citations") or []
        if cits:
            errors.append("abstained_must_not_have_citations")
        if str(r.get("answer") or "").strip():
            errors.append("abstained_must_not_have_answer")
    if r.get("certified") is True or r.get("n06_full_conformance") is True:
        # 为什么：响应体误标认证不得过门
        errors.append("honesty_certified_flag_forbidden")
    return {
        "ok": not errors,
        "errors": errors,
        "certified": False,
        "n06_full_conformance": False,
    }


def evaluate_gateway_contract_gate(
    responses: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """N06 Gateway 契约门槛门：汇总 validate；certified 恒 false。

    Args:
        responses: 网关响应列表。

    Returns:
        gate 字典；``certified`` / ``n06_full_conformance`` 恒 false。
    """
    items = list(responses or [])
    issues: List[str] = []
    if not items:
        issues.append("no_gateway_responses")
    checked = [validate_gateway_response(x) for x in items]
    passed = sum(1 for g in checked if g.get("ok") is True)
    if items and passed != len(items):
        issues.append("gateway_contract_failures")
    for g in checked:
        if "honesty_certified_flag_forbidden" in (g.get("errors") or []):
            issues.append("honesty_certified_flag_forbidden")
            break
    ok = bool(items) and passed == len(items) and not issues
    return {
        "gate": "gateway_contract",
        "ok": ok,
        "passed": passed,
        "total": len(items),
        "required": True,
        "issues": issues,
        "certified": False,
        "n06_full_conformance": False,
        "note": "FactLedger query gateway F.1 slice; not unified Appendix-F Gateway",
    }


# 为什么：N06 统一入口含 wiki/index/materials_chat/graphrag；其它 Agent 全出口仍可并行
UNIFIED_QUERY_GATEWAY_ROUTES: Tuple[str, ...] = (
    "fact",
    "object_set",
    "wiki",
    "index",
    "materials_chat",
    "graphrag",
)


def unified_query_gateway_routes() -> Dict[str, Any]:
    """返回 N06 统一 Query Gateway 当前支持的路由轴。

    Returns:
        routes；``certified`` 恒 false。
    """
    return {
        "routes": list(UNIFIED_QUERY_GATEWAY_ROUTES),
        "certified": False,
        "n06_full_conformance": False,
        "wiki_index_routes": True,
        "materials_chat_route": True,
        "materials_nonrag_gateway": True,
        "graphrag_route": True,
        "note": (
            "Core unified entry for fact+object_set+wiki+index+materials_chat"
            "+graphrag F.1; not all other apps / not N06 certified"
        ),
    }


def require_unified_query_route(route: str) -> str:
    """校验统一 Gateway 路由名。

    Args:
        route: ``fact`` / ``object_set`` / ``wiki`` / ``index`` /
            ``materials_chat`` / ``graphrag``。

    Returns:
        规范化小写路由名。

    Raises:
        FactLedgerError: 不在矩阵内。
    """
    r = (route or "").strip().lower()
    if r not in UNIFIED_QUERY_GATEWAY_ROUTES:
        # 为什么：避免 apps↔fact_ledger 模块级循环；错误类型仍为 FactLedgerError
        from core.harness.knowledge_pipeline.fact_ledger import FactLedgerError

        raise FactLedgerError(
            f"unified_query_gateway unsupported route={route!r}; "
            f"routes={list(UNIFIED_QUERY_GATEWAY_ROUTES)}"
        )
    return r


def graphrag_to_f1_envelope(
    *,
    tenant_id: str,
    result: Optional[Dict[str, Any]],
    query: str = "",
) -> Dict[str, Any]:
    """GraphRAG retrieve 结果经 N21 信封后映射为附录 F.1。

    Args:
        tenant_id: 租户。
        result: GraphRAGRetriever.retrieve 回执（可已含 ``n21_query``）。
        query: 原始查询。
    """
    from core.apps.evaluation.query_abstain_citations import (
        attach_graphrag_n21_envelope,
    )

    raw = result if isinstance(result, dict) else {}
    n21 = raw.get("n21_query") if isinstance(raw.get("n21_query"), dict) else None
    if n21 is None:
        wrapped = attach_graphrag_n21_envelope(raw, query=query)
        n21 = wrapped.get("n21_query") if isinstance(wrapped, dict) else {}
    return _n21_to_f1_envelope(
        tenant_id=tenant_id,
        route="graphrag",
        n21=n21 if isinstance(n21, dict) else {},
    )


def materials_chat_to_f1_envelope(
    *,
    tenant_id: str,
    output: Optional[Dict[str, Any]],
    kind: str = "auto",
) -> Dict[str, Any]:
    """MaterialsChat 输出经 N21 enforce 后映射为附录 F.1 信封。

    Args:
        tenant_id: 租户。
        output: MaterialsChat Agent 输出 dict。
        kind: ``auto`` / ``rag`` / ``shortcut`` / ``cache_hit``；已 enforce 则直映。
    """
    from core.apps.evaluation.query_abstain_citations import (
        enforce_materials_chat_cache_hit_output,
        enforce_materials_chat_output,
        enforce_materials_chat_shortcut_output,
        is_materials_cache_hit,
        is_materials_trivial_bypass,
    )

    raw = output if isinstance(output, dict) else {}
    k = (kind or "auto").strip().lower()
    # 为什么：已过 N21 门的输出勿二次 RAG enforce（trivial 会被误 abstain）
    if raw.get("n21_enforced") is True and str(raw.get("n21_channel") or "").strip():
        n21 = raw
    elif k == "shortcut" or (
        k == "auto" and is_materials_trivial_bypass(raw)
    ):
        n21 = enforce_materials_chat_shortcut_output(raw)
    elif k == "cache_hit" or (k == "auto" and is_materials_cache_hit(raw)):
        n21 = enforce_materials_chat_cache_hit_output(raw)
    else:
        n21 = enforce_materials_chat_output(raw)
    # 为什么：trivial 捷径允许无 citations 的确定性答案进 F.1
    allow_empty = n21.get("n21_shortcut") is True
    return _n21_to_f1_envelope(
        tenant_id=tenant_id,
        route="materials_chat",
        n21=n21,
        allow_empty_citations=allow_empty,
    )


def _n21_to_f1_envelope(
    *,
    tenant_id: str,
    route: str,
    n21: Dict[str, Any],
    allow_empty_citations: bool = False,
) -> Dict[str, Any]:
    """将 N21 查询形响应映射为附录 F.1 信封。

    Args:
        tenant_id: 租户。
        route: ``wiki`` / ``index`` / ``materials_chat`` / ``graphrag``。
        n21: N21 查询形 / MaterialsChat enforce 回执。
        allow_empty_citations: trivial 捷径允许无引用命中。
    """
    abstained = n21.get("abstained") is True
    cites_raw = n21.get("citations") or []
    citations: List[Dict[str, str]] = []
    if isinstance(cites_raw, list) and not abstained:
        for c in cites_raw:
            if not isinstance(c, dict):
                continue
            sid = str(c.get("source_id") or c.get("source") or "").strip()
            if not sid:
                continue
            citations.append(
                {
                    "fact_id": "",
                    "source_id": sid,
                    "locator": str(c.get("locator") or ""),
                }
            )
    answer = str(n21.get("answer") or "").strip()
    if abstained or (not citations and not (allow_empty_citations and answer)):
        return _empty_f1_envelope(
            tenant_id=tenant_id,
            route_reason=f"unified:{route}:abstain",
            abstained=True,
        )
    hit_tag = "trivial" if allow_empty_citations and not citations else "hit"
    env = _empty_f1_envelope(
        tenant_id=tenant_id,
        route_reason=f"unified:{route}:{hit_tag}",
        abstained=False,
        answer=answer or f"{route}_hit",
        citations=citations,
        confidence="low" if allow_empty_citations and not citations else "medium",
    )
    plan = list(env.get("route_plan") or [])
    if "unified" not in plan:
        env["route_plan"] = ["unified", *plan]
    env["n21_enforced"] = n21.get("n21_enforced") is True
    env["n21_channel"] = str(n21.get("n21_channel") or "")
    env["certified"] = False
    env["n06_full_conformance"] = False
    return env


def _empty_f1_envelope(
    *,
    tenant_id: str,
    route_reason: str,
    abstained: bool = True,
    answer: str = "",
    citations: Optional[List[Dict[str, str]]] = None,
    facts: Optional[List[Dict[str, Any]]] = None,
    confidence: str = "low",
) -> Dict[str, Any]:
    """构造附录 F.1 最小信封（统一 Gateway 共用）。"""
    cites = list(citations or [])
    cov = 1.0 if cites and not abstained else 0.0
    resp = {
        "answer": answer if not abstained else "",
        "citations": [] if abstained else cites,
        "route_plan": [route_reason.split(":", 1)[0] if ":" in route_reason else route_reason],
        "route_reason": route_reason,
        "confidence": confidence if not abstained else "low",
        "confidence_factors": {
            "evidence_coverage": cov,
            "source_authority": "high" if cites and not abstained else "low",
            "conflict": False,
            "coverage": cov,
            "freshness": "valid" if cites and not abstained else "unknown",
        },
        "partial": False,
        "degraded": False,
        "abstained": abstained,
        "conflicts": [],
        "facts": list(facts or []),
        "tenant_id": tenant_id,
    }
    gate = validate_gateway_response(resp)
    resp["gateway_contract_ok"] = gate["ok"]
    return resp

def evaluate_unified_query_gateway_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N06 统一 Gateway 门槛门；certified 恒 false。

    Args:
        suite: ``run_unified_query_gateway_suite`` 回执。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n06_full_conformance") is True:
        issues.append("honesty_certified_flag_forbidden")
    # 为什么：本 deepen 须声明 wiki/index + materials RAG/nonrag 已接线
    if s.get("wiki_index_routes") is not True:
        issues.append("wiki_index_routes_required")
    if s.get("materials_chat_route") is not True:
        issues.append("materials_chat_route_required")
    if s.get("materials_nonrag_gateway") is not True:
        issues.append("materials_nonrag_gateway_required")
    if s.get("graphrag_route") is not True:
        issues.append("graphrag_route_required")
    return {
        "gate": "unified_query_gateway",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n06_full_conformance": False,
        "wiki_index_routes": True,
        "materials_chat_route": True,
        "materials_nonrag_gateway": True,
        "graphrag_route": True,
        "note": (
            "fact+object_set+wiki+index+materials_chat+graphrag unify; "
            "not all other apps / N06 certified"
        ),
    }
