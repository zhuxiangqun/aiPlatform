"""
Semantic Suggestions API (Phase 3 — LLM-driven evolution).

Endpoints for generating and evaluating ontology evolution suggestions
via LLM-driven semantic analysis (merge detection, field gap analysis,
relation inference).
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Body, Query
from pydantic import BaseModel
from core.harness.knowledge.domain_router import DomainRouter

router = APIRouter(tags=["wiki-semantic-suggestions"])


class SemanticSuggestRequest(BaseModel):
    """SemanticSuggestRequest。"""
    collection: str = DomainRouter.default_collection()
    max_suggestions: int = 5
    confidence_threshold: float = 0.7
    include_llm: bool = True


@router.get("/suggestions", response_model=Dict[str, Any])
async def list_pending_suggestions(collection: str = DomainRouter.default_collection()):
    """List pending ontology learning suggestions (new_class / new_property /。

    Args:
        collection: collection 参数。
    """
    from core.harness.knowledge.knowledge_ontology import load_pending_suggestions

    suggestions = load_pending_suggestions(collection)
    return {"collection": collection, "count": len(suggestions), "suggestions": suggestions}


@router.post("/suggestions/semantic", response_model=Dict[str, Any])
async def generate_semantic_suggestions_endpoint(req: SemanticSuggestRequest = Body(default=None)):
    """Generate semantic ontology evolution suggestions via LLM (Tier 2).

    Args:
        req: req 参数。
    """
    if req is None:
        req = SemanticSuggestRequest()

    if not req.include_llm:
        from core.harness.knowledge.knowledge_ontology import add_suggestions_from_patterns
        suggestions = add_suggestions_from_patterns(
            collection_id=req.collection,
        )
        # 为什么：默认路径 — semantic suggestions (rule) 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(req.collection or "semantic-suggest")
            note_external_resume(
                sid,
                source="wiki.semantic_suggestions.generate",
                run_id=sid,
                extra={"source": "rule", "total": len(suggestions)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on wiki.semantic_suggestions.generate",
                exc_info=True,
            )
        return {"suggestions": suggestions, "total": len(suggestions), "source": "rule"}

    try:
        from core.apps.evaluation.knowledge_evolution_llm import generate_semantic_suggestions
        suggestions = await generate_semantic_suggestions(
            collection_id=req.collection,
            max_suggestions=req.max_suggestions,
            confidence_threshold=req.confidence_threshold,
        )
        # 为什么：默认路径 — semantic suggestions (llm) 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(req.collection or "semantic-suggest")
            note_external_resume(
                sid,
                source="wiki.semantic_suggestions.generate",
                run_id=sid,
                extra={"source": "llm", "total": len(suggestions)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on wiki.semantic_suggestions.generate",
                exc_info=True,
            )
        return {"suggestions": suggestions, "total": len(suggestions), "source": "llm"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Semantic suggestion generation failed: {e}")


@router.post("/suggestions/{suggestion_id}/impact", response_model=Dict[str, Any])
async def predict_suggestion_impact(suggestion_id: str, collection: str = DomainRouter.default_collection()):
    """Predict the impact scope of accepting an evolution suggestion.

    Args:
        suggestion_id: suggestion 标识。
        collection: collection 参数。
    """
    from core.harness.knowledge.knowledge_ontology import load_pending_suggestions  # P0-A2 修复: 恢复原模块(定义处)
    from core.harness.knowledge.knowledge_ontology import get_ontology  # P0-A2 修复: 恢复原模块(定义处)
    from core.apps.evaluation.knowledge_evolution_llm import predict_evolution_impact

    suggestions = load_pending_suggestions(collection)
    suggestion = next((s for s in suggestions if s.get("id") == suggestion_id), None)
    if not suggestion:
        raise HTTPException(status_code=404, detail=f"Suggestion '{suggestion_id}' not found")

    onto = get_ontology()
    impact = predict_evolution_impact(suggestion, onto)
    return impact
