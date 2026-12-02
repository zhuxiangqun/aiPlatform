"""
Platform Quota routes — tenant quota snapshot and usage CRUD.

Migrated from aiPlat-core/core/api/routers/quota.py per architecture contract.
"""
from __future__ import annotations
from api.schemas_response import StatusResponse
import logging


from typing import Dict, Annotated, Optional, Any

from fastapi import APIRouter, Depends, HTTPException, Request

from core.api.deps import actor_from_http, rbac_guard
from core.api.core_facade import get_tenant_store  # P0-A3
from core.api.facades.runtime_facade import KernelRuntime, get_kernel_runtime

router = APIRouter(prefix="/platform/quota", tags=["quota"])

RuntimeDep = Annotated[Optional[KernelRuntime], Depends(get_kernel_runtime)]


def _store(rt: Optional[KernelRuntime]):
    # P0-A3: tenant quota/usage reads via injected platform TenantStore first.
    return get_tenant_store() or (getattr(rt, "execution_store", None) if rt else None)


@router.get("/quota/snapshot", response_model=StatusResponse)
async def get_quota_snapshot(tenant_id: str, http_request: Request, rt: RuntimeDep = None):
    """获取 quota_snapshot。

    Args:
        tenant_id: 租户 ID。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    deny = await rbac_guard(
        http_request=http_request,
        payload=None,
        action="quota_read",
        resource_type="tenant_quota",
        resource_id=str(tenant_id),
    )
    if deny:
        return deny
    item = await store.get_tenant_quota(tenant_id=str(tenant_id))
    if not item:
        raise HTTPException(status_code=404, detail="tenant_quota_not_found")
    return item


@router.put("/quota/snapshot", response_model=StatusResponse)
async def put_quota_snapshot(request: dict, http_request: Request, rt: RuntimeDep = None):
    """put_quota_snapshot。

    Args:
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    tenant_id = (request or {}).get("tenant_id")
    quota = (request or {}).get("quota")
    version = (request or {}).get("version")
    if not tenant_id:
        raise HTTPException(status_code=400, detail="tenant_id is required")
    if not isinstance(quota, dict):
        raise HTTPException(status_code=400, detail="quota must be an object")
    deny = await rbac_guard(
        http_request=http_request,
        payload=request if isinstance(request, dict) else None,
        action="quota_upsert",
        resource_type="tenant_quota",
        resource_id=str(tenant_id),
    )
    if deny:
        return deny
    if version is not None:
        try:
            version = int(version)
        except Exception:
            raise HTTPException(status_code=400, detail="invalid version")
    saved = await store.upsert_tenant_quota(tenant_id=str(tenant_id), quota=quota, version=version)
    try:
        actor0 = actor_from_http(http_request, request if isinstance(request, dict) else None)
        await store.add_audit_log(
            action="tenant_quota_upsert",
            status="ok",
            tenant_id=str(tenant_id),
            actor_id=str(actor0.get("actor_id") or "system"),
            actor_role=str(actor0.get("actor_role") or "") or None,
            resource_type="tenant_quota",
            resource_id=str(tenant_id),
            detail={"version": saved.get("version")},
        )
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(tenant_id)
        note_external_resume(
            sid,
            source="platform.quota.snapshot",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on platform.quota.snapshot",
            exc_info=True,
        )
    return saved


@router.get("/quota/usage", response_model=StatusResponse)
async def get_quota_usage(
    http_request: Request,
    tenant_id: str,
    day_start: Optional[str] = None,
    day_end: Optional[str] = None,
    metric_key: Optional[str] = None,
    limit: int = 500,
    offset: int = 0,
    rt: RuntimeDep = None,
):
    """获取 quota_usage。

    Args:
        http_request: http_request 参数。
        tenant_id: 租户 ID。
        day_start: day_start 参数。
        day_end: day_end 参数。
        metric_key: metric_key 参数。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    deny = await rbac_guard(
        http_request=http_request,
        payload=None,
        action="quota_usage_read",
        resource_type="tenant_quota",
        resource_id=str(tenant_id),
    )
    if deny:
        return deny
    return await store.list_tenant_usage(
        tenant_id=str(tenant_id),
        day_start=day_start,
        day_end=day_end,
        metric_key=metric_key,
        limit=limit,
        offset=offset,
    )
