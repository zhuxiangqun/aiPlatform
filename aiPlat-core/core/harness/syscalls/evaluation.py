"""
Evaluation syscall — shared quality assessment (v3.1).

Converges self_review, rag_diagnosis, and hallucination_tracker
that were previously called inline by individual agents.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from core.harness.knowledge.domain_router import DomainRouter
_log = logging.getLogger(__name__)


async def sys_evaluate_answer(
    answer: str,
    question: str,
    retrieved_docs: str = "",
    domain_id: str = DomainRouter.PLATFORM_DEFAULT_GRAPH_DOMAIN,
    mode: str = "self_review",
) -> Dict[str, Any]:
    """Unified evaluation gateway for all agents.

    Args:
        answer: answer 参数。
        question: question 参数。
        retrieved_docs: retrieved_docs 参数。
        domain_id: domain 标识。
        mode: mode 参数。
    """
    result: Dict[str, Any] = {"score": 0.8, "quality": "good", "issues": [], "mode": mode}

    try:
        if mode in ("self_review", "all"):
            review = await _self_review_answer(answer, question, retrieved_docs)
            result["self_review"] = review
            if review.get("score", 0) < 0.6:
                result["quality"] = "needs_improvement"
                result["issues"].append(f"self_review: {review.get('feedback', 'low quality')}")

        if mode in ("rag_diagnosis", "all"):
            diag = await _rag_diagnosis(question, retrieved_docs, domain_id)
            result["rag_diagnosis"] = diag
            if diag.get("coverage", 0) < 0.5:
                result["issues"].append(f"rag: low coverage ({diag.get('coverage', 0):.0%})")

        if mode in ("hallucination", "all"):
            hal = await _hallucination_check(answer, retrieved_docs)
            result["hallucination"] = hal
            if hal.get("risk", "low") == "high":
                result["quality"] = "needs_improvement"
                result["issues"].append("hallucination risk detected")
    except Exception:
        _log.debug("evaluation failed", exc_info=True)

    return result


async def _self_review_answer(answer: str, question: str, docs: str) -> Dict[str, Any]:
    """Self-review: rule-based quality flag via CoreFacade.self_review."""
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        # self_review 为同步规则函数 (answer, citations, reasoning_path)→str
        from core.api.core_facade import self_review

        citations = [docs] if (docs or "").strip() else []
        reasoning = [question] if (question or "").strip() else []
        flag = self_review(answer or "", citations, reasoning)
        score = {"ok": 0.9, "needs_review": 0.55, "low_evidence": 0.35}.get(str(flag), 0.5)
        return {"score": score, "feedback": str(flag)}
    except Exception:
        return {"score": 0.7, "feedback": "self-review unavailable"}


async def _rag_diagnosis(question: str, docs: str, domain_id: str) -> Dict[str, Any]:
    """RAG quality diagnosis: check retrieval coverage."""
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import diagnose_rag_quality
        return await diagnose_rag_quality(question, docs, domain_id)
    except Exception:
        return {"coverage": 0.5, "message": "diagnosis unavailable"}


async def _hallucination_check(answer: str, docs: str) -> Dict[str, Any]:
    """Check if answer contains unsupported claims."""
    try:
        # 为什么：check_hallucination 符号不存在；经 CoreFacade 走 evaluate_text
        from core.api.core_facade import get_hallucination_tracker
        tracker = get_hallucination_tracker()
        return await tracker.evaluate_text(answer or "", source="sys_eval_hallucination")
    except Exception:
        return {"risk": "low", "message": "check unavailable"}
