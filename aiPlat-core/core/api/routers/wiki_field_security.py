"""
Field-Level Security API (cell/field-level access control).

Endpoints for managing field-level permission rules including
visibility constraints and redaction strategies per entity field.
"""

import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Body, Query
from pydantic import BaseModel
from core.harness.knowledge.domain_router import DomainRouter

router = APIRouter(tags=["wiki-field-security"])


class FieldPermissionRequest(BaseModel):
    """FieldPermissionRequest。"""
    entity_uri: str
    field_name: str
    visibility: str = "all"
    redaction_strategy: str = "mask"


@router.get("/field-permissions", response_model=Dict[str, Any])
async def list_field_permissions(collection: str = DomainRouter.default_collection()):
    """List all field-level permission rules for a collection（管理端薄 UI 列表）。

    Args:
        collection: collection 参数。
    """
    from core.policy.field_level_security import load_field_permissions
    perms = load_field_permissions(collection_id=collection)
    return {
        "collection": collection,
        "permissions": [p.to_dict() for p in perms],
        "total": len(perms),
        # 为什么：诚实锁 — 本列表仅管理规则，不宣称 N07/N22 certified
        "certified": False,
    }


@router.get("/field-permissions/{entity_uri:path}", response_model=Dict[str, Any])
async def get_field_permissions(entity_uri: str, collection: str = DomainRouter.default_collection()):
    """Get field-level permission rules for an entity.

    Args:
        entity_uri: entity_uri 参数。
        collection: collection 参数。
    """
    from core.policy.field_level_security import load_field_permissions
    perms = load_field_permissions(collection_id=collection)
    applicable = [p.to_dict() for p in perms if p.entity_uri == entity_uri]
    return {"entity_uri": entity_uri, "permissions": applicable, "total": len(applicable)}


@router.put("/field-permissions", response_model=Dict[str, Any])
async def set_field_permission_endpoint(req: FieldPermissionRequest, collection: str = DomainRouter.default_collection()):
    """Set a field-level permission rule (visibility + redaction strategy).

    Args:
        req: req 参数。
        collection: collection 参数。
    """
    from core.policy.field_level_security import set_field_permission
    perm = set_field_permission(
        entity_uri=req.entity_uri,
        field_name=req.field_name,
        visibility=req.visibility,
        redaction_strategy=req.redaction_strategy,
        collection_id=collection,
    )
    # 为什么：默认路径 — field permission set 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(req.entity_uri or "")[:200] or "field-perm"
        note_external_resume(
            sid,
            source="wiki.field_permissions.set",
            run_id=sid,
            extra={"field_name": str(req.field_name or "")[:80]},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on wiki.field_permissions.set",
            exc_info=True,
        )
    return {"status": "ok", "permission": perm.to_dict()}


@router.delete("/field-permissions", response_model=Dict[str, Any])
async def remove_field_permission_endpoint(
    entity_uri: str = Body(...),
    field_name: str = Body(default=""),
    collection: str = DomainRouter.default_collection(),
):
    """Remove field-level permission(s). Pass empty field_name to clear all for entity.

    Args:
        entity_uri: entity_uri 参数。
        field_name: field_name 参数。
        collection: collection 参数。
    """
    from core.policy.field_level_security import remove_field_permission
    ok = remove_field_permission(entity_uri, field_name, collection_id=collection)
    return {"status": "ok" if ok else "not_found"}
