"""
Wiki Ontology Export API — OWL/RDF export and inference engine.
"""

from typing import Any, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from core.harness.knowledge.domain_router import DomainRouter

router = APIRouter(tags=["wiki-ontology-export"])

# ── OWL/RDF Export (Phase 5) ─────────────────────────────────────

@router.get("/export", response_model=Dict[str, Any])
async def export_ontology_rdf(
    format: str = "turtle",
    collection: str = DomainRouter.default_collection(),
    actor_role: str = "",
    actor_scopes: str = "",
):
    """Export T-Box + A-Box as OWL/RDF.

    Args:
        format: format 参数。
        collection: collection 参数。
        actor_role: 调用方角色；透传字段 ACL。
        actor_scopes: 逗号分隔 scopes；透传字段 ACL。
    """
    try:
        from core.harness.knowledge.knowledge_abox_builder import build_abox
        from core.harness.knowledge.knowledge_ontology import export_to_owl_rdf

        build_abox(collection_id=collection)
        scopes = [s.strip() for s in (actor_scopes or "").split(",") if s.strip()] or None
        # 为什么：OWL 导出旁路 retrieve，须透传身份做 A-Box 字段 ACL
        rdf_text = export_to_owl_rdf(
            format=format,
            actor_role=actor_role or "",
            actor_scopes=scopes,
            collection_id=collection,
        )

        content_types = {
            "turtle": "text/turtle",
            "rdfxml": "application/rdf+xml",
            "ntriples": "application/n-triples",
        }
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(rdf_text, media_type=content_types.get(format, "text/plain"))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Export failed: {e}")


@router.get("/export/learned", response_model=Dict[str, Any])
async def export_learned_ontology(
    format: str = "turtle",
    collection: str = DomainRouter.default_collection(),
    actor_role: str = "",
    actor_scopes: str = "",
):
    """Ontology learning output: pending suggestions -> OWL/Turtle.

    Args:
        format: format 参数。
        collection: collection 参数。
        actor_role: 调用方角色；透传字段 ACL。
        actor_scopes: 逗号分隔 scopes；透传字段 ACL。
    """
    from core.harness.knowledge.knowledge_ontology import (
        export_suggestions_to_owl, write_suggestions_owl_file)

    scopes = [s.strip() for s in (actor_scopes or "").split(",") if s.strip()] or None
    # 为什么：learned TTL 写盘旁路 retrieve，须透传身份做字段 ACL
    ttl = export_suggestions_to_owl(
        collection_id=collection,
        actor_role=actor_role or "",
        actor_scopes=scopes,
    )
    path = write_suggestions_owl_file(
        collection_id=collection,
        actor_role=actor_role or "",
        actor_scopes=scopes,
    )
    return {
        "format": format,
        "collection": collection,
        "classes": ttl.count("owl:Class"),
        "properties": ttl.count("owl:ObjectProperty"),
        "persisted": path,
        "ttl": ttl,
    }


@router.get("/infer", response_model=Dict[str, Any])
async def run_inference_engine(collection: str = DomainRouter.default_collection()):
    """Run full inference engine and return suggested edges.

    Args:
        collection: collection 参数。
    """
    try:
        from core.harness.knowledge.knowledge_abox_builder import build_abox
        from core.apps.evaluation.knowledge_validator import TripleStore  # P0-A2 修复: 恢复原模块(定义处)
        from core.apps.evaluation.knowledge_validator import run_full_inference  # P0-A2 修复: 恢复原模块(定义处)
        from core.apps.evaluation.knowledge_validator import _short  # P0-A2 修复: 恢复原模块(定义处)
        onto = build_abox(collection_id=collection)
        store = TripleStore(onto.triples)
        inference = run_full_inference(store)

        suggestions = []
        for kind in ("transitive", "source_chain"):
            for inf in inference.get(kind, []):
                suggestions.append({
                    "kind": kind,
                    "from": _short(inf["subject"]),
                    "relation": inf["predicate"].replace("http://aiplat.local/knowledge#", ""),
                    "to": _short(inf["object"]),
                })

        out = {
            "summary": inference.get("summary", ""),
            "suggestions": suggestions,
            "total": len(suggestions),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference failed: {e}")

    # 为什么：默认路径 — ontology export infer 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume
        from core.harness.utils.execute_session import mint_execute_session_id

        sid = mint_execute_session_id(
            kind="wiki-ontology",
            target_id=str(collection or "infer"),
            session_id=None,
        )
        note_external_resume(
            str(sid or ""),
            source="wiki.ontology.export_infer",
            extra={
                "collection": str(collection or ""),
                "total": int((out or {}).get("total") or 0),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on wiki.ontology.export_infer",
            exc_info=True,
        )
    return out
