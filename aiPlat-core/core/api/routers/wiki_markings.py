"""
Wiki Markings API — ontology entity markings and permissions endpoints.
Extracted from wiki.py:5240-5349 (Markings API section).
Parent router should include_router with prefix="/ontology".
"""

import logging
from typing import Any, Dict, List

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel
from core.harness.knowledge.domain_router import DomainRouter

router = APIRouter(tags=["wiki-markings"])


# ══════════════════════════════════════════════════════════════
# Request Models
# ══════════════════════════════════════════════════════════════

class MarkingSetRequest(BaseModel):
    """MarkingSetRequest。"""
    entity_uri: str
    label: str
    level: int = 2  # 1=public, 2=internal, 3=confidential, 4=restricted
    scope: str = ""


class MarkingDeleteRequest(BaseModel):
    """MarkingDeleteRequest。"""
    entity_uri: str
    label: str = ""


# ══════════════════════════════════════════════════════════════
# Markings Endpoints
# ══════════════════════════════════════════════════════════════

@router.put("/markings", response_model=Dict[str, Any])
async def set_entity_marking(req: MarkingSetRequest, collection: str = DomainRouter.default_collection()):
    """Set a marking on an ontology entity.

    Args:
        req: req 参数。
        collection: collection 参数。
    """
    from core.harness.knowledge.knowledge_markings import set_marking, MarkingLevel
    try:
        level = MarkingLevel(max(1, min(4, req.level)))
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid level: {req.level}")

    marking = set_marking(
        entity_uri=req.entity_uri,
        label=req.label,
        level=level,
        scope=req.scope,
        collection_id=collection,
    )
    # 为什么：默认路径 — ontology marking set 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(req.entity_uri or "")[:200] or "marking"
        note_external_resume(
            sid,
            source="wiki.markings.set",
            run_id=sid,
            extra={"label": str(req.label or "")[:80]},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on wiki.markings.set",
            exc_info=True,
        )
    return {"status": "ok", "marking": marking.to_dict()}


@router.delete("/markings", response_model=Dict[str, Any])
async def remove_entity_marking(req: MarkingDeleteRequest, collection: str = DomainRouter.default_collection()):
    """Remove a marking from an entity (or all if label is empty).

    Args:
        req: req 参数。
        collection: collection 参数。
    """
    from core.harness.knowledge.knowledge_markings import remove_marking
    ok = remove_marking(
        entity_uri=req.entity_uri,
        label=req.label,
        collection_id=collection,
    )
    return {"status": "ok" if ok else "not_found", "removed": ok}


@router.get("/markings/{entity_uri:path}", response_model=Dict[str, Any])
async def get_entity_marking_info(
    entity_uri: str,
    collection: str = DomainRouter.default_collection(),
    resolve_effective: bool = True,
):
    """Get explicit + effective markings for an entity, with propagation traces.

    Args:
        entity_uri: entity_uri 参数。
        collection: collection 参数。
        resolve_effective: resolve_effective 参数。
    """
    from core.api.core_facade import (
        get_entity_markings,
    )
    from core.harness.knowledge.knowledge_markings import get_propagation_tree  # P0-A2 修复: 恢复原模块(定义处)
    if resolve_effective:
        result = get_propagation_tree(entity_uri, collection_id=collection)
    else:
        result = get_entity_markings(entity_uri, collection_id=collection, resolve_effective=False)
    return result


# ══════════════════════════════════════════════════════════════
# Permissions Endpoints
# ══════════════════════════════════════════════════════════════

@router.put("/permissions", response_model=Dict[str, Any])
async def grant_entity_permission(
    entity_uri: str = Body(...),
    role: str = Body(...),
    actions: List[str] = Body(...),
    collection: str = DomainRouter.default_collection(),
):
    """Grant per-object permission on an ontology entity.

    Args:
        entity_uri: entity_uri 参数。
        role: role 参数。
        actions: actions 参数。
        collection: collection 参数。
    """
    from core.policy.object_permission import grant_object_permission
    perm = grant_object_permission(
        entity_uri=entity_uri,
        role=role,
        actions=actions,
        collection_id=collection,
    )
    return {"status": "ok", "permission": perm.to_dict()}


@router.delete("/permissions", response_model=Dict[str, Any])
async def revoke_entity_permission(
    entity_uri: str = Body(...),
    role: str = Body(default=""),
    action: str = Body(default=""),
    collection: str = DomainRouter.default_collection(),
):
    """Revoke a per-object permission.

    Args:
        entity_uri: entity_uri 参数。
        role: role 参数。
        action: action 参数。
        collection: collection 参数。
    """
    from core.policy.object_permission import revoke_object_permission
    ok = revoke_object_permission(
        entity_uri=entity_uri,
        role=role,
        action=action,
        collection_id=collection,
    )
    return {"status": "ok" if ok else "not_found", "revoked": ok}


@router.get("/permissions/{entity_uri:path}", response_model=Dict[str, Any])
async def list_entity_permissions(
    entity_uri: str,
    collection: str = DomainRouter.default_collection(),
):
    """List all effective permissions for an ontology entity.

    Args:
        entity_uri: entity_uri 参数。
        collection: collection 参数。
    """
    from core.policy.object_permission import get_effective_permissions
    perms = get_effective_permissions(entity_uri, collection_id=collection)
    return {"entity_uri": entity_uri, "permissions": perms}
