"""
WriteBack API (Phase 5 — external system integration).

Endpoints for registering, listing, and removing writeback targets
that push ontology changes to external systems on trigger actions.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Body, Query
from pydantic import BaseModel
from core.harness.knowledge.domain_router import DomainRouter

router = APIRouter(tags=["wiki-writeback"])


class WritebackRegisterRequest(BaseModel):
    """WritebackRegisterRequest。"""
    target_type: str = "rest_webhook"
    target_endpoint: str
    trigger_actions: List[str] = ["create", "update"]
    field_mapping: Dict[str, str] = {}
    auth: Dict[str, str] = {}


@router.get("/writebacks", response_model=Dict[str, Any])
async def list_writebacks(collection: str = DomainRouter.default_collection()):
    """List all registered writeback configurations.

    Args:
        collection: collection 参数。
    """
    from core.apps.evaluation.knowledge_writeback import load_writebacks
    configs = load_writebacks(collection_id=collection)
    return {"writebacks": [c.to_dict() for c in configs], "total": len(configs)}


@router.post("/writebacks", response_model=Dict[str, Any])
async def register_writeback_endpoint(req: WritebackRegisterRequest, collection: str = DomainRouter.default_collection()):
    """Register a new writeback target.

    Args:
        req: req 参数。
        collection: collection 参数。
    """
    from core.apps.evaluation.knowledge_writeback import register_writeback  # P0-A2 修复: 恢复原模块(定义处)
    from core.apps.evaluation.knowledge_writeback import WriteBackConfig  # P0-A2 修复: 恢复原模块(定义处)
    from core.apps.evaluation.knowledge_writeback import WriteBackTarget  # P0-A2 修复: 恢复原模块(定义处)
    try:
        target = WriteBackTarget(req.target_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid target_type: {req.target_type}")

    config = WriteBackConfig(
        target_type=target,
        target_endpoint=req.target_endpoint,
        trigger_actions=req.trigger_actions,
        field_mapping=req.field_mapping,
        auth=req.auth,
    )
    register_writeback(config, collection_id=collection)
    # 为什么：默认路径 — wiki writeback register 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(req.target_endpoint or collection or "writeback")
        note_external_resume(
            sid,
            source="wiki.writebacks.register",
            run_id=sid,
            extra={"target_type": str(req.target_type), "collection": str(collection)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on wiki.writebacks.register",
            exc_info=True,
        )
    return {"status": "ok", "config": config.to_dict()}


@router.delete("/writebacks", response_model=Dict[str, Any])
async def unregister_writeback_endpoint(target_endpoint: str, collection: str = DomainRouter.default_collection()):
    """Remove a writeback target.

    Args:
        target_endpoint: target_endpoint 参数。
        collection: collection 参数。
    """
    from core.apps.evaluation.knowledge_writeback import unregister_writeback
    ok = unregister_writeback(target_endpoint, collection_id=collection)
    return {"status": "ok" if ok else "not_found"}
