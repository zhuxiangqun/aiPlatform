"""FDE N02 ObjectType 人审发布 — 薄路由，经 CoreFacade。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(tags=["fde-object-type-publish"])


class ObjectTypeDraftBody(BaseModel):
    """提交 ObjectType 草稿。"""

    object_type_id: str = Field(..., min_length=1)
    version: str = Field(..., min_length=1)
    definition: Dict[str, Any] = Field(default_factory=dict)
    actor: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)


class ObjectTypeTransitionBody(BaseModel):
    """ObjectType 状态转换。"""

    to_status: str = Field(..., min_length=1)
    actor: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)
    role: str = Field(
        "",
        description="caller role for N02 publish RBAC (required on publish)",
    )


class ObjectTypeGateBody(BaseModel):
    """门槛门探针（可选附带 suite）。"""

    suite: Optional[Dict[str, Any]] = None


class ObjectTypeBulkItem(BaseModel):
    """批量转换单项。"""

    tenant_id: str = Field(..., min_length=1)
    object_type_id: str = Field(..., min_length=1)
    version: str = Field(..., min_length=1)
    to_status: str = Field(..., min_length=1)


class ObjectTypeBulkBody(BaseModel):
    """N02 residual：多租户批量状态转换（非种子替换）。"""

    items: List[ObjectTypeBulkItem] = Field(default_factory=list)
    actor: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)
    role: str = Field(
        "",
        description="caller role for N02 publish RBAC (required when any item publishes)",
    )


@router.post("/object-types/drafts")
async def submit_object_type_draft_route(
    body: ObjectTypeDraftBody = Body(...),
    tenant_id: str = Query(..., description="tenant id (required)"),
):
    """提交 ObjectType 草稿。

    Args:
        body: 草稿载荷。
        tenant_id: 租户。
    """
    from core.api.core_facade import submit_object_type_draft

    try:
        out = submit_object_type_draft(
            tenant_id=tenant_id,
            object_type_id=body.object_type_id,
            version=body.version,
            definition=body.definition,
            actor=body.actor,
            reason=body.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.object_type_id or tenant_id)
        note_external_resume(
            sid,
            source="fde.object_types.draft",
            run_id=sid,
            extra={"tenant_id": str(tenant_id), "version": str(body.version or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.object_types.draft",
            exc_info=True,
        )
    return out


@router.post("/object-types/{object_type_id}/versions/{version}/transition")
async def transition_object_type_route(
    object_type_id: str,
    version: str,
    body: ObjectTypeTransitionBody = Body(...),
    tenant_id: str = Query(..., description="tenant id (required)"),
):
    """ObjectType 状态转换（publish 须 role）。

    Args:
        object_type_id: 类型 id。
        version: 版本。
        body: 转换载荷。
        tenant_id: 租户。
    """
    from core.api.core_facade import transition_object_type

    try:
        out = transition_object_type(
            tenant_id=tenant_id,
            object_type_id=object_type_id,
            version=version,
            to_status=body.to_status,
            actor=body.actor,
            reason=body.reason,
            role=body.role,
        )
    except ValueError as exc:
        msg = str(exc)
        code = 403 if "rbac denied" in msg else 400
        raise HTTPException(status_code=code, detail=msg) from exc
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(object_type_id or tenant_id)
        note_external_resume(
            sid,
            source="fde.object_types.transition",
            run_id=sid,
            extra={
                "tenant_id": str(tenant_id),
                "version": str(version),
                "to_status": str(body.to_status or ""),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.object_types.transition",
            exc_info=True,
        )
    return out


@router.get("/object-types/{object_type_id}")
async def get_published_object_type_route(
    object_type_id: str,
    tenant_id: str = Query(..., description="tenant id (required)"),
    version: Optional[str] = Query(None),
):
    """读取已发布 ObjectType。

    Args:
        object_type_id: 类型 id。
        tenant_id: 租户。
        version: 可选版本。
    """
    from core.api.core_facade import get_published_object_type

    out = get_published_object_type(
        tenant_id=tenant_id,
        object_type_id=object_type_id,
        version=version,
    )
    if not out:
        raise HTTPException(status_code=404, detail="object_type_not_published")
    return out


@router.get("/object-types")
async def list_object_type_versions_route(
    tenant_id: str = Query(..., description="tenant id (required)"),
    object_type_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
):
    """列出 ObjectType 版本行。

    Args:
        tenant_id: 租户。
        object_type_id: 可选类型过滤。
        status: 可选状态过滤。
        limit: 条数上限。
    """
    from core.api.core_facade import list_object_type_versions

    return {
        "items": list_object_type_versions(
            tenant_id=tenant_id,
            object_type_id=object_type_id or "",
            status=status or "",
            limit=limit,
        )
    }


@router.post("/object-types/bulk-transition")
async def bulk_transition_object_types_route(
    body: ObjectTypeBulkBody = Body(...),
):
    """N02 residual：多租户批量状态转换（非种子替换 / 非 certified）。

    Args:
        body: items + actor/reason/role。
    """
    from core.api.core_facade import bulk_transition_object_types

    try:
        out = bulk_transition_object_types(
            [item.model_dump() for item in body.items],
            actor=body.actor,
            reason=body.reason,
            role=body.role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        sid = f"ot-bulk-{_uuid.uuid4().hex[:8]}"
        note_external_resume(
            sid,
            source="fde.object_types.bulk_transition",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.object_types.bulk_transition",
            exc_info=True,
        )
    return out


@router.post("/object-types/product/bulk-transition")
async def bulk_transition_object_types_product_route(
    body: ObjectTypeBulkBody = Body(...),
) -> Dict[str, Any]:
    """N02 产品面：默认可用多租户批量转换（非 certified）。

    Args:
        body: items + actor/reason/role。
    """
    from core.api.core_facade import bulk_transition_object_types_product

    out = bulk_transition_object_types_product(
        [item.model_dump() for item in body.items],
        actor=body.actor,
        reason=body.reason,
        role=body.role,
    )
    if out.get("status") == "invalid":
        raise HTTPException(status_code=400, detail=out.get("error") or "invalid")
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        sid = f"ot-bulk-prod-{_uuid.uuid4().hex[:8]}"
        note_external_resume(
            sid,
            source="fde.object_types.bulk_transition_product",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.object_types.bulk_transition_product",
            exc_info=True,
        )
    return out


@router.post("/object-types/product/bulk-transition/suite")
async def run_bulk_portal_product_suite_route() -> Dict[str, Any]:
    """N02 产品面：bulk 套件。"""
    from core.api.core_facade import run_bulk_portal_product_suite

    return run_bulk_portal_product_suite()


@router.post("/object-types/product/bulk-transition/gate")
async def evaluate_bulk_portal_product_gate_route(
    body: ObjectTypeGateBody = Body(default_factory=ObjectTypeGateBody),
) -> Dict[str, Any]:
    """N02 产品面：bulk 门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_bulk_portal_product_gate,
        run_bulk_portal_product_suite,
    )

    suite = body.suite if body.suite is not None else run_bulk_portal_product_suite()
    return evaluate_bulk_portal_product_gate(suite)


class ObjectTypeSeedAuthorityBody(BaseModel):
    """N02 residual：published 覆盖 seed 权威解析。"""

    tenant_id: str = Field(..., min_length=1)
    seed_path: str = Field(..., min_length=1)
    object_type_ids: Optional[List[str]] = None
    output_root: Optional[str] = None
    write: bool = False


@router.post("/object-types/seed-authority")
async def apply_published_seed_authority_route(
    body: ObjectTypeSeedAuthorityBody = Body(...),
):
    """N02 residual：有界 published-over-seed（非全量种子替换 / 非 certified）。

    Args:
        body: 租户 + 种子路径 + 可选类型列表。
    """
    from core.api.core_facade import apply_published_seed_authority

    out = apply_published_seed_authority(
        tenant_id=body.tenant_id,
        seed_path=body.seed_path,
        object_type_ids=body.object_type_ids,
        output_root=body.output_root,
        write=body.write,
    )
    if out.get("status") == "invalid":
        raise HTTPException(status_code=400, detail=out.get("error") or "invalid")
    # 为什么：默认路径 — seed-authority apply 登记 Session
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        rid = str(
            (out or {}).get("run_id")
            or (out or {}).get("apply_id")
            or ""
        ) if isinstance(out, dict) else ""
        sid = str(
            getattr(body, "session_id", None)
            or rid
            or f"seed-auth-{_uuid.uuid4().hex[:12]}"
        )
        note_external_resume(
            sid,
            source="fde.object_types.seed_authority.apply",
            run_id=rid,
            extra={
                "tenant_id": str(body.tenant_id or ""),
                "write": bool(body.write),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.object_types.seed_authority.apply",
            exc_info=True,
        )
    return out


@router.post("/object-types/seed-authority/suite")
async def run_seed_replacement_suite_route():
    """N02 residual：种子权威覆盖套件。"""
    from core.api.core_facade import run_seed_replacement_suite

    return run_seed_replacement_suite()


@router.post("/object-types/seed-authority/gate")
async def evaluate_seed_replacement_gate_route(
    body: ObjectTypeGateBody = Body(default_factory=ObjectTypeGateBody),
):
    """N02 residual：种子权威覆盖门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_seed_replacement_gate,
        run_seed_replacement_suite,
    )

    suite = body.suite if body.suite is not None else run_seed_replacement_suite()
    return evaluate_seed_replacement_gate(suite)


class ObjectTypeSeedAuthorityProductBody(BaseModel):
    """N02 产品面：published-over-seed（种子须在 workspace_seeds）。"""

    tenant_id: str = Field(..., min_length=1)
    seed_path: str = Field(default="")
    object_type_ids: Optional[List[str]] = None
    output_root: Optional[str] = None
    write: bool = False


@router.get("/object-types/product/seed-files")
async def list_object_type_seed_catalog_route() -> Dict[str, Any]:
    """N02 产品面：列举 workspace_seeds ObjectType 种子（只读）。"""
    from core.api.core_facade import list_knowledge_object_type_seed_catalog

    return list_knowledge_object_type_seed_catalog()


@router.post("/object-types/product/seed-authority")
async def apply_published_seed_authority_product_route(
    body: ObjectTypeSeedAuthorityProductBody = Body(...),
) -> Dict[str, Any]:
    """N02 产品面：默认可用 published-over-seed（非 certified）。

    Args:
        body: 租户 + 可选种子路径 / 类型列表。
    """
    from core.api.core_facade import apply_published_seed_authority_product

    out = apply_published_seed_authority_product(
        tenant_id=body.tenant_id,
        seed_path=body.seed_path,
        object_type_ids=body.object_type_ids,
        output_root=body.output_root,
        write=body.write,
    )
    if out.get("status") == "invalid":
        raise HTTPException(status_code=400, detail=out.get("error") or "invalid")
    if out.get("status") == "denied":
        raise HTTPException(status_code=403, detail=out.get("reason") or "denied")
    # 为什么：默认路径 — seed-authority product apply 登记 Session
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        rid = str(
            (out or {}).get("run_id")
            or (out or {}).get("apply_id")
            or ""
        ) if isinstance(out, dict) else ""
        sid = str(
            getattr(body, "session_id", None)
            or rid
            or f"seed-auth-p-{_uuid.uuid4().hex[:12]}"
        )
        note_external_resume(
            sid,
            source="fde.object_types.seed_authority_product.apply",
            run_id=rid,
            extra={
                "tenant_id": str(body.tenant_id or ""),
                "write": bool(body.write),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.object_types.seed_authority_product.apply",
            exc_info=True,
        )
    return out


class ObjectTypeSeedAuthorityBackupBody(BaseModel):
    """N02 产品面：权威镜像 backup / restore。"""

    tenant_id: str = Field(..., min_length=1)
    output_root: Optional[str] = None
    backup_id: str = Field(default="")


@router.get("/object-types/product/seed-authority/backups")
async def list_seed_authority_backups_route(
    tenant_id: str,
    limit: int = 20,
) -> Dict[str, Any]:
    """N02 产品面：列举 allowlist 权威备份（有界）。

    Args:
        tenant_id: 租户。
        limit: 列表上限（服务端钳制 ≤20）。
    """
    from core.api.core_facade import list_knowledge_seed_authority_backups

    out = list_knowledge_seed_authority_backups(
        tenant_id=tenant_id,
        limit=max(1, min(int(limit or 20), 20)),
    )
    if out.get("status") == "invalid":
        raise HTTPException(status_code=400, detail=out.get("error") or "invalid")
    if out.get("status") == "denied":
        raise HTTPException(status_code=403, detail=out.get("reason") or "denied")
    return out


@router.post("/object-types/product/seed-authority/backup")
async def backup_seed_authority_snapshot_route(
    body: ObjectTypeSeedAuthorityBackupBody = Body(...),
) -> Dict[str, Any]:
    """N02 产品面：backup allowlist 权威镜像（非 in-tree seeds）。

    Args:
        body: 租户 + 可选 output_root。
    """
    from core.api.core_facade import backup_knowledge_seed_authority_snapshot

    out = backup_knowledge_seed_authority_snapshot(
        tenant_id=body.tenant_id,
        output_root=body.output_root,
    )
    if out.get("status") == "invalid":
        raise HTTPException(status_code=400, detail=out.get("error") or "invalid")
    if out.get("status") == "denied":
        raise HTTPException(status_code=403, detail=out.get("reason") or "denied")
    # 为什么：默认路径 — seed authority backup 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(
            (out or {}).get("backup_id")
            or body.tenant_id
            or "seed-backup"
        )
        note_external_resume(
            sid,
            source="fde.object_types.seed_authority.backup",
            run_id=sid,
            extra={"tenant_id": body.tenant_id},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.object_types.seed_authority.backup",
            exc_info=True,
        )
    return out


@router.post("/object-types/product/seed-authority/restore")
async def restore_seed_authority_snapshot_route(
    body: ObjectTypeSeedAuthorityBackupBody = Body(...),
) -> Dict[str, Any]:
    """N02 产品面：restore allowlist 权威镜像（非 certified）。

    Args:
        body: 租户 + backup_id。
    """
    from core.api.core_facade import restore_knowledge_seed_authority_snapshot

    if not str(body.backup_id or "").strip():
        raise HTTPException(status_code=400, detail="backup_id_required")
    out = restore_knowledge_seed_authority_snapshot(
        tenant_id=body.tenant_id,
        backup_id=str(body.backup_id),
        output_root=body.output_root,
    )
    if out.get("status") == "invalid":
        raise HTTPException(status_code=400, detail=out.get("error") or "invalid")
    if out.get("status") == "denied":
        raise HTTPException(status_code=403, detail=out.get("reason") or "denied")
    # 为什么：默认路径 — seed authority restore 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.backup_id or body.tenant_id or "seed-restore")
        note_external_resume(
            sid,
            source="fde.object_types.seed_authority.restore",
            run_id=sid,
            extra={"tenant_id": body.tenant_id},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.object_types.seed_authority.restore",
            exc_info=True,
        )
    return out


@router.post("/object-types/product/seed-authority/suite")
async def run_seed_authority_product_suite_route() -> Dict[str, Any]:
    """N02 产品面：种子权威套件。"""
    from core.api.core_facade import run_seed_authority_product_suite

    return run_seed_authority_product_suite()


@router.post("/object-types/product/seed-authority/gate")
async def evaluate_seed_authority_product_gate_route(
    body: ObjectTypeGateBody = Body(default_factory=ObjectTypeGateBody),
) -> Dict[str, Any]:
    """N02 产品面：种子权威门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_seed_authority_product_gate,
        run_seed_authority_product_suite,
    )

    suite = body.suite if body.suite is not None else run_seed_authority_product_suite()
    return evaluate_seed_authority_product_gate(suite)


@router.post("/object-types/suite")
async def run_object_type_publish_suite_route():
    """运行 N02 ObjectType 人审发布套件。"""
    from core.api.core_facade import run_object_type_publish_suite

    return run_object_type_publish_suite()


@router.post("/object-types/gate")
async def evaluate_object_type_publish_gate_route(
    body: ObjectTypeGateBody = Body(default_factory=ObjectTypeGateBody),
):
    """评估 N02 ObjectType 人审发布门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_object_type_publish_gate,
        run_object_type_publish_suite,
    )

    suite = body.suite if body.suite is not None else run_object_type_publish_suite()
    return evaluate_object_type_publish_gate(suite)
