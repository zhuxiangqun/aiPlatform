"""
Platform Approvals routes — approval request CRUD.

Migrated from aiPlat-core/core/api/routers/approvals.py per architecture contract.
"""
from __future__ import annotations
import logging
from core.api.core_facade import DomainRouter
from datetime import datetime, timezone


from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from auth.deps import require_auth
from core.api.deps import actor_from_http, rbac_guard
from core.api.utils.governance import change_links, gate_error_envelope, ui_url
from core.api.utils.run_contract import wrap_execution_result_as_run_summary
from core.api.facades.runtime_facade import get_kernel_runtime
from api.schemas_response import ApprovalListResponse, ApprovalActionResponse, StatusResponse


router = APIRouter(prefix="/platform", tags=["approvals"])


def _ts_to_iso(value: Any) -> Optional[str]:
    """Normalize store timestamps (float epoch / datetime / str) → ISO string."""
    if value is None or value == "":
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat()
        except (OverflowError, OSError, ValueError):
            return str(value)
    return str(value)


def _normalize_approval_list_response(res: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure ApprovalListResponse fields match schema (string timestamps)."""
    items_out = []
    for it in res.get("items") or []:
        if not isinstance(it, dict):
            continue
        row = dict(it)
        for key in ("created_at", "updated_at", "expires_at"):
            if key in row:
                iso = _ts_to_iso(row.get(key))
                if key == "expires_at":
                    row[key] = iso
                else:
                    row[key] = iso or ""
        items_out.append(row)
    out = dict(res)
    out["items"] = items_out
    if "total" not in out:
        out["total"] = len(items_out)
    return out


def _rt():
    return get_kernel_runtime()


def _store():
    """Prefer KernelRuntime.execution_store; else open Core's shared ExecutionStore.

    Platform process often has no KernelRuntime wired at startup (unlike Core).
    Without this fallback, /platform/approvals* returns 503 and hybrid clients
    must fall back to /api/core/approvals.
    """
    rt = _rt()
    store = getattr(rt, "execution_store", None) if rt else None
    if store:
        return store
    try:
        from core.api.core_facade import get_execution_store

        return get_execution_store()
    except Exception as e:
        logging.warning("approvals: get_execution_store failed: %s", e)
        return None


def _approval_mgr():
    """Lazy ApprovalManager — same pattern as learning_releases / conversations."""
    rt = _rt()
    mgr = getattr(rt, "approval_manager", None) if rt else None
    if mgr:
        return mgr
    store = _store()
    try:
        from core.api.core_facade import ApprovalManager

        mgr = ApprovalManager(execution_store=store) if store else ApprovalManager()
        if rt is not None:
            try:
                setattr(rt, "approval_manager", mgr)
            except Exception as e:
                logging.warning("approvals: cannot attach manager to runtime: %s", e)
        return mgr
    except Exception as e:
        logging.warning("approvals: ApprovalManager init failed: %s", e, exc_info=True)
        return None


@router.get("/approvals", response_model=ApprovalListResponse)
async def list_approvals(
    status: Optional[str] = None,
    tenant_id: Optional[str] = None,
    actor_id: Optional[str] = None,
    run_id: Optional[str] = None,
    operation: Optional[str] = None,
    user_id: Optional[str] = None,
    include_related_counts: bool = False,
    order_by: str = "created_at",
    order_dir: str = "desc",
    limit: int = 100,
    offset: int = 0,
    _auth: str = Depends(require_auth),
):
    """列出 approvals。

    Args:
        status: status 参数。
        tenant_id: 租户 ID。
        actor_id: actor 标识。
        run_id: 运行 ID。
        operation: operation 参数。
        user_id: 用户 ID。
        include_related_counts: include_related_counts 参数。
        order_by: order_by 参数。
        order_dir: order_dir 参数。
        limit: 返回条数上限。
        offset: 分页偏移。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    res = await store.list_approval_requests(
        status=status,
        user_id=user_id,
        tenant_id=tenant_id,
        actor_id=actor_id,
        run_id=run_id,
        operation=operation,
        include_related_counts=include_related_counts,
        order_by=order_by,
        order_dir=order_dir,
        limit=limit,
        offset=offset,
    )
    # enrich with derived change linkage + UI links
    try:
        ids = [str(x.get("request_id")) for x in (res.get("items") or []) if isinstance(x, dict) and x.get("request_id")]
        mapping = await store.get_change_linkages_for_approval_request_ids(ids)
        out_items = []
        for it in res.get("items") or []:
            if not isinstance(it, dict):
                continue
            aid = str(it.get("request_id") or "")
            lk = mapping.get(aid) or {}
            cid = lk.get("change_id")
            it2 = dict(it)
            if cid:
                it2["change_id"] = str(cid)
                it2["change_links"] = change_links(str(cid))
            out_items.append(it2)
        res["items"] = out_items
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    return _normalize_approval_list_response(res)


@router.get("/approvals/pending", response_model=ApprovalListResponse)
async def list_pending_approvals(
    user_id: Optional[str] = None,
    order_by: str = "priority_score",
    order_dir: str = "desc",
    limit: int = 200,
    offset: int = 0,
    _auth: str = Depends(require_auth),
):
    # Prefer store listing (no in-memory manager required). Lazily resolve store first.
    """列出 pending_approvals。

    Args:
        user_id: 用户 ID。
        order_by: order_by 参数。
        order_dir: order_dir 参数。
        limit: 返回条数上限。
        offset: 分页偏移。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    store = _store()
    if store:
        res = await store.list_approval_requests(
            status="pending",
            user_id=user_id,
            include_related_counts=True,
            order_by=order_by,
            order_dir=order_dir,
            limit=limit,
            offset=offset,
        )
        try:
            ids = [str(x.get("request_id")) for x in (res.get("items") or []) if isinstance(x, dict) and x.get("request_id")]
            mapping = await store.get_change_linkages_for_approval_request_ids(ids)
            out_items = []
            for it in res.get("items") or []:
                if not isinstance(it, dict):
                    continue
                aid = str(it.get("request_id") or "")
                lk = mapping.get(aid) or {}
                cid = lk.get("change_id")
                it2 = dict(it)
                if cid:
                    it2["change_id"] = str(cid)
                    it2["change_links"] = change_links(str(cid))
                out_items.append(it2)
            res["items"] = out_items
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        return _normalize_approval_list_response(res)

    mgr = _approval_mgr()
    if not mgr:
        raise HTTPException(status_code=503, detail="ApprovalManager not initialized")

    # Fallback: memory-only (rare)
    out = []
    try:
        items = mgr.get_pending_requests(user_id=user_id)
        for r in items:
            out.append(
                {
                    "request_id": r.request_id,
                    "user_id": r.user_id,
                    "operation": r.operation,
                    "status": r.status.value,
                    "details": r.details,
                    "rule_id": r.rule_id,
                    "rule_type": r.rule_type.value if r.rule_type else None,
                    "is_first_time": r.is_first_time,
                    "created_at": r.created_at.isoformat(),
                    "updated_at": r.updated_at.isoformat(),
                    "expires_at": r.expires_at.isoformat() if r.expires_at else None,
                    "metadata": r.metadata,
                }
            )
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    return _normalize_approval_list_response({"items": out, "total": len(out)})


@router.get("/approvals/unattended", response_model=StatusResponse)
async def list_unattended_approvals(
    http_request: Request,
    visibility: str = "inbox",
    pending_only: bool = True,
    session_id: Optional[str] = None,
    limit: int = 200,
    _auth: str = Depends(require_auth),
):
    """OpenWorker P1: park queue for tool approvals under attendance=inbox|auto.

    Args:
        http_request: http_request 参数。
        visibility: visibility 参数。
        pending_only: pending_only 参数。
        session_id: 会话 ID。
        limit: 返回条数上限。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    deny = await rbac_guard(
        http_request=http_request,
        payload=None,
        action="approvals_read",
        resource_type="approvals",
        resource_id="unattended",
    )
    if deny:
        return deny
    from core.api.core_facade import list_unattended_approval_inbox

    return list_unattended_approval_inbox(
        visibility=visibility,
        pending_only=pending_only,
        session_id=session_id or "",
        limit=limit,
    )


@router.post("/approvals/unattended/attendance", response_model=StatusResponse)
async def set_unattended_attendance_route(
    body: Dict[str, Any],
    http_request: Request,
    _auth: str = Depends(require_auth),
):
    """set_unattended_attendance_route。

    Args:
        body: 请求体。
        http_request: http_request 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="approvals_write",
        resource_type="approvals",
        resource_id="unattended_attendance",
    )
    if deny:
        return deny
    from core.api.core_facade import set_unattended_attendance

    session_id = str((body or {}).get("session_id") or DomainRouter.default_session())
    mode = str((body or {}).get("attendance") or (body or {}).get("mode") or "attended")
    out = set_unattended_attendance(session_id, mode)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(session_id)
        note_external_resume(
            sid,
            source="platform.approvals.unattended.attendance",
            run_id=sid,
            extra={"mode": mode},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on platform.approvals.unattended.attendance",
            exc_info=True,
        )
    return out


@router.post("/approvals/unattended/{item_id}/resolve", response_model=StatusResponse)
async def resolve_unattended_approval_route(
    item_id: str,
    body: Dict[str, Any],
    http_request: Request,
    _auth: str = Depends(require_auth),
):
    """resolve_unattended_approval_route。

    Args:
        item_id: item 标识。
        body: 请求体。
        http_request: http_request 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="approvals_write",
        resource_type="approvals",
        resource_id=str(item_id),
    )
    if deny:
        return deny
    from core.api.core_facade import resolve_unattended_approval

    actor = actor_from_http(http_request)
    resolved_by = str(
        (body or {}).get("resolved_by")
        or (actor or {}).get("user_id")
        or (actor or {}).get("actor_id")
        or ""
    )
    resolution = str((body or {}).get("resolution") or (body or {}).get("decision") or "")
    out = resolve_unattended_approval(item_id, resolution, resolved_by=resolved_by)
    if not out.get("ok"):
        raise HTTPException(status_code=404, detail="Unattended approval item not found")
    try:
        from core.api.core_facade import note_external_resume

        sid = str((body or {}).get("session_id") or item_id)
        note_external_resume(
            sid,
            source="platform.approvals.unattended.resolve",
            run_id=sid,
            extra={"item_id": str(item_id), "resolution": resolution},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on platform.approvals.unattended.resolve",
            exc_info=True,
        )
    return out


def _resolve_trusted_approver(http_request: Request, body: Optional[Dict[str, Any]]) -> str:
    """解析可信签批人；失败抛 HTTPException 403。

    Args:
        http_request: FastAPI Request。
        body: 可选请求体（开发态 body.approved_by 兜底）。
    """
    try:
        from api.rest.routes import _resolve_identity
        from core.api.core_facade import require_trusted_approver_or_reject

        ident = _resolve_identity(http_request)
        body_claim = (
            str((body or {}).get("approved_by") or "").strip()
            if isinstance(body, dict)
            else ""
        )
        approved_by, err = require_trusted_approver_or_reject(
            resolved_actor_id=getattr(ident, "actor_id", None),
            body_approved_by=body_claim,
        )
    except ImportError:
        approved_by, err = None, "approval_actor_required"
    if err or not approved_by:
        raise HTTPException(
            status_code=403,
            detail=gate_error_envelope(
                code=str(err or "approval_actor_required"),
                message="trusted_approval_actor_required",
                next_actions=[{"type": "reauth", "label": "重新登录"}],
            ),
        )
    return str(approved_by)


@router.get("/approvals/exemptions", response_model=StatusResponse)
async def list_approval_exemptions(
    http_request: Request,
    active_only: bool = False,
    _auth: str = Depends(require_auth),
):
    """列出 P0-G 审批豁免台账（YAML）。

    Args:
        http_request: FastAPI Request。
        active_only: 仅未撤销且未过期。
        _auth: 鉴权依赖。
    """
    _ = http_request
    from core.api.core_facade import list_exemptions

    items = list_exemptions(active_only=bool(active_only))
    rows = [ex.to_dict() for ex in items]
    return {"status": "ok", "items": rows, "total": len(rows)}


@router.post("/approvals/exemptions", response_model=StatusResponse)
async def upsert_approval_exemption(
    body: Dict[str, Any],
    http_request: Request,
    _auth: str = Depends(require_auth),
):
    """新增或覆盖一条具名+到期豁免；签批人取可信身份。

    Args:
        body: tool_pattern / expires_at / rationale / exemption_id 等。
        http_request: FastAPI Request。
        _auth: 鉴权依赖。
    """
    payload = body if isinstance(body, dict) else {}
    deny = await rbac_guard(
        http_request=http_request,
        payload=payload,
        action="approvals_write",
        resource_type="approvals",
        resource_id="exemptions",
    )
    if deny:
        return deny
    approved_by = _resolve_trusted_approver(http_request, payload)
    from core.api.core_facade import get_exemption_ledger

    ledger = get_exemption_ledger()
    ex, err = ledger.upsert(payload, approved_by=approved_by)
    if err or ex is None:
        raise HTTPException(
            status_code=422,
            detail=gate_error_envelope(
                code=str(err or "exemption_invalid"),
                message="exemption_upsert_rejected",
                next_actions=[{"type": "fix", "label": "检查 tool_pattern/expires_at/approved_by"}],
            ),
        )
    try:
        store = _store()
        if store:
            actor0 = actor_from_http(http_request, payload)
            await store.add_audit_log(
                action="approval_exemption_upsert",
                status="ok",
                tenant_id=str(actor0.get("tenant_id") or "") or None,
                actor_id=str(approved_by),
                actor_role=str(actor0.get("actor_role") or "") or None,
                resource_type="approval_exemption",
                resource_id=str(ex.exemption_id),
                detail={"tool_pattern": ex.tool_pattern, "expires_at": ex.expires_at},
            )
    except Exception as e:
        logging.warning("approvals: exemption upsert audit failed: %s", e, exc_info=True)
    return {"status": "ok", "item": ex.to_dict()}


@router.post("/approvals/exemptions/{exemption_id}/revoke", response_model=StatusResponse)
async def revoke_approval_exemption(
    exemption_id: str,
    body: Dict[str, Any],
    http_request: Request,
    _auth: str = Depends(require_auth),
):
    """撤销一条豁免（具名操作人 + 写回 YAML）。

    Args:
        exemption_id: 豁免 ID。
        body: 可选字段（开发态 approved_by 兜底）；可传空对象。
        http_request: FastAPI Request。
        _auth: 鉴权依赖。
    """
    payload = body if isinstance(body, dict) else {}
    deny = await rbac_guard(
        http_request=http_request,
        payload=payload,
        action="approvals_write",
        resource_type="approvals",
        resource_id="exemptions",
    )
    if deny:
        return deny
    revoked_by = _resolve_trusted_approver(http_request, payload)
    from core.api.core_facade import get_exemption_ledger

    ledger = get_exemption_ledger()
    ex, err = ledger.revoke(str(exemption_id), revoked_by=revoked_by)
    if err == "exemption_not_found" or ex is None:
        raise HTTPException(status_code=404, detail="Exemption not found")
    if err:
        raise HTTPException(
            status_code=422,
            detail=gate_error_envelope(
                code=str(err),
                message="exemption_revoke_rejected",
            ),
        )
    try:
        store = _store()
        if store:
            actor0 = actor_from_http(http_request, payload)
            await store.add_audit_log(
                action="approval_exemption_revoke",
                status="ok",
                tenant_id=str(actor0.get("tenant_id") or "") or None,
                actor_id=str(revoked_by),
                actor_role=str(actor0.get("actor_role") or "") or None,
                resource_type="approval_exemption",
                resource_id=str(exemption_id),
                detail={},
            )
    except Exception as e:
        logging.warning("approvals: exemption revoke audit failed: %s", e, exc_info=True)
    return {"status": "ok", "item": ex.to_dict()}


@router.get("/approvals/{request_id}", response_model=StatusResponse)
async def get_approval_request(request_id: str, _auth: str = Depends(require_auth)):
    """获取 approval_request。

    Args:
        request_id: request 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    mgr = _approval_mgr()
    if not mgr:
        raise HTTPException(status_code=503, detail="ApprovalManager not initialized")
    r = await mgr.get_request_async(str(request_id)) if hasattr(mgr, "get_request_async") else mgr.get_request(str(request_id))
    if not r:
        raise HTTPException(status_code=404, detail="Approval request not found")
    resp: Dict[str, Any] = {
        "request_id": r.request_id,
        "user_id": r.user_id,
        "operation": r.operation,
        "status": r.status.value,
        "details": r.details,
        "rule_id": r.rule_id,
        "rule_type": r.rule_type.value if r.rule_type else None,
        "is_first_time": r.is_first_time,
        "created_at": r.created_at.isoformat(),
        "updated_at": r.updated_at.isoformat(),
        "expires_at": r.expires_at.isoformat() if r.expires_at else None,
        "metadata": r.metadata,
        "result": {
            "decision": r.result.decision.value,
            "comments": r.result.comments,
            "approved_by": r.result.approved_by,
            "timestamp": r.result.timestamp.isoformat(),
        }
        if r.result
        else None,
    }

    store = _store()
    if store:
        try:
            calls = await store.list_syscall_events(approval_request_id=request_id, limit=200, offset=0)
        except Exception:
            calls = {"items": [], "total": 0}
        try:
            execs = await store.list_agent_executions_by_approval_request_id(request_id, limit=50, offset=0)
        except Exception:
            execs = {"items": [], "total": 0}

        resp["related"] = {"agent_executions": execs, "syscall_events": calls}
        resp.setdefault("links", {})
        resp["links"]["audit_ui"] = ui_url(f"/diagnostics/audit?request_id={str(request_id)}")
        try:
            lk = await store.get_change_linkages_for_approval_request_ids([str(request_id)])
            one = lk.get(str(request_id)) or {}
            cid = one.get("change_id")
            if cid:
                resp["change_id"] = str(cid)
                resp["links"].update(change_links(str(cid)))
        except Exception as e:
            logging.warning(str(e), exc_info=True)

    return resp


@router.get("/approvals/{request_id}/audit", response_model=StatusResponse)
async def get_approval_audit(request_id: str, _auth: str = Depends(require_auth)):
    # backward-compatible alias
    """获取 approval_audit。

    Args:
        request_id: request 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await get_approval_request(request_id)


@router.post("/approvals/{request_id}/approve", response_model=ApprovalActionResponse)
async def approve_request(request_id: str, request: dict, http_request: Request, _auth: str = Depends(require_auth)):
    """approve_request。

    Args:
        request_id: request 标识。
        request: FastAPI Request。
        http_request: http_request 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    mgr = _approval_mgr()
    if not mgr:
        raise HTTPException(status_code=503, detail="ApprovalManager not initialized")
    deny = await rbac_guard(
        http_request=http_request,
        payload=request if isinstance(request, dict) else None,
        action="approve",
        resource_type="approval_request",
        resource_id=str(request_id),
    )
    if deny:
        return deny

    # SLA enforcement: disallow approving expired requests (product-level).
    try:
        r0 = await mgr.get_request_async(str(request_id)) if hasattr(mgr, "get_request_async") else mgr.get_request(str(request_id))
        if r0 and getattr(r0, "status", None):
            from datetime import datetime, timezone
            from core.api.core_facade import RequestStatus

            expired = False
            try:
                expired = bool(r0.is_expired())
            except Exception:
                expired = False
            if not expired and getattr(r0, "expires_at", None) is not None:
                try:
                    exp = r0.expires_at
                    if isinstance(exp, (int, float)):
                        exp = datetime.fromtimestamp(float(exp), tz=timezone.utc)
                    elif getattr(exp, "tzinfo", None) is None and hasattr(exp, "replace"):
                        exp = exp.replace(tzinfo=timezone.utc)
                    expired = datetime.now(timezone.utc) > exp
                except Exception:
                    expired = False
            if r0.status in (RequestStatus.EXPIRED,) or (
                r0.status == RequestStatus.PENDING and expired
            ):
                raise HTTPException(
                    status_code=409,
                    detail=gate_error_envelope(
                        code="approval_expired",
                        message="approval_request_expired",
                        approval_request_id=str(request_id),
                        next_actions=[{"type": "refresh", "label": "刷新"}],
                    ),
                )
    except HTTPException:
        raise
    except Exception as e:
        logging.warning(str(e), exc_info=True)

    # P0-G G2：签批人仅可信身份；禁止 body 默认 admin
    comments = (request or {}).get("comments", "") if isinstance(request, dict) else ""
    try:
        from api.rest.routes import _resolve_identity
        from core.api.core_facade import (
            require_trusted_approver_or_reject,
        )

        ident = _resolve_identity(http_request)
        body_claim = (
            str((request or {}).get("approved_by") or "").strip()
            if isinstance(request, dict)
            else ""
        )
        approved_by, err = require_trusted_approver_or_reject(
            resolved_actor_id=getattr(ident, "actor_id", None),
            body_approved_by=body_claim,
        )
    except ImportError:
        approved_by, err = None, "approval_actor_required"
    if err or not approved_by:
        raise HTTPException(
            status_code=403,
            detail=gate_error_envelope(
                code=str(err or "approval_actor_required"),
                message="trusted_approval_actor_required",
                approval_request_id=str(request_id),
                next_actions=[{"type": "reauth", "label": "重新登录"}],
            ),
        )
    updated = await mgr.approve(request_id=request_id, approved_by=approved_by, comments=comments)
    if not updated:
        raise HTTPException(status_code=404, detail="Approval request not found")

    store = _store()
    # PR-08: run_events linkage (best-effort)
    try:
        meta = updated.metadata if isinstance(getattr(updated, "metadata", None), dict) else {}
        if store and meta.get("run_id"):
            await store.append_run_event(
                run_id=str(meta.get("run_id")),
                event_type="approval_approved",
                trace_id=None,
                tenant_id=str(meta.get("tenant_id")) if meta.get("tenant_id") else None,
                payload={"approval_request_id": str(request_id), "approved_by": str(approved_by), "comments": str(comments or "")},
            )
    except Exception as e:
        logging.warning(str(e), exc_info=True)

    if store:
        try:
            actor0 = actor_from_http(http_request, request if isinstance(request, dict) else None)
            await store.add_audit_log(
                action="approval_approve",
                status="ok",
                tenant_id=str(actor0.get("tenant_id") or "") or None,
                actor_id=str(approved_by),
                actor_role=str(actor0.get("actor_role") or "") or None,
                resource_type="approval_request",
                resource_id=str(request_id),
                detail={"comments": comments},
            )
        except Exception as e:
            logging.warning(str(e), exc_info=True)
    out = {"status": updated.status.value, "request_id": updated.request_id}
    # 为什么：默认路径 — approvals.approve 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        meta = updated.metadata if isinstance(getattr(updated, "metadata", None), dict) else {}
        sid = str(
            (request or {}).get("session_id")
            or meta.get("session_id")
            or meta.get("run_id")
            or request_id
        )
        note_external_resume(
            sid,
            source="platform.approvals.approve",
            run_id=str(meta.get("run_id") or request_id),
            extra={"request_id": str(request_id), "approved_by": str(approved_by)},
        )
    except Exception:
        logging.debug(
            "note_external_resume failed on platform.approvals.approve",
            exc_info=True,
        )
    return out


@router.post("/approvals/{request_id}/reject", response_model=ApprovalActionResponse)
async def reject_request(request_id: str, request: dict, http_request: Request, _auth: str = Depends(require_auth)):
    """reject_request。

    Args:
        request_id: request 标识。
        request: FastAPI Request。
        http_request: http_request 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    mgr = _approval_mgr()
    if not mgr:
        raise HTTPException(status_code=503, detail="ApprovalManager not initialized")
    deny = await rbac_guard(
        http_request=http_request,
        payload=request if isinstance(request, dict) else None,
        action="reject",
        resource_type="approval_request",
        resource_id=str(request_id),
    )
    if deny:
        return deny

    comments = (request or {}).get("comments", "") if isinstance(request, dict) else ""
    try:
        from api.rest.routes import _resolve_identity
        from core.api.core_facade import (
            require_trusted_approver_or_reject,
        )

        ident = _resolve_identity(http_request)
        body_claim = (
            str((request or {}).get("rejected_by") or "").strip()
            if isinstance(request, dict)
            else ""
        )
        rejected_by, err = require_trusted_approver_or_reject(
            resolved_actor_id=getattr(ident, "actor_id", None),
            body_approved_by=body_claim,
        )
    except ImportError:
        rejected_by, err = None, "approval_actor_required"
    if err or not rejected_by:
        raise HTTPException(
            status_code=403,
            detail=gate_error_envelope(
                code=str(err or "approval_actor_required"),
                message="trusted_approval_actor_required",
                approval_request_id=str(request_id),
                next_actions=[{"type": "reauth", "label": "重新登录"}],
            ),
        )
    updated = await mgr.reject(request_id=request_id, rejected_by=rejected_by, comments=comments)
    if not updated:
        raise HTTPException(status_code=404, detail="Approval request not found")

    store = _store()
    # PR-08: run_events linkage (best-effort)
    try:
        meta = updated.metadata if isinstance(getattr(updated, "metadata", None), dict) else {}
        if store and meta.get("run_id"):
            await store.append_run_event(
                run_id=str(meta.get("run_id")),
                event_type="approval_rejected",
                trace_id=None,
                tenant_id=str(meta.get("tenant_id")) if meta.get("tenant_id") else None,
                payload={"approval_request_id": str(request_id), "rejected_by": str(rejected_by), "comments": str(comments or "")},
            )
    except Exception as e:
        logging.warning(str(e), exc_info=True)

    if store:
        try:
            actor0 = actor_from_http(http_request, request if isinstance(request, dict) else None)
            await store.add_audit_log(
                action="approval_reject",
                status="ok",
                tenant_id=str(actor0.get("tenant_id") or "") or None,
                actor_id=str(rejected_by),
                actor_role=str(actor0.get("actor_role") or "") or None,
                resource_type="approval_request",
                resource_id=str(request_id),
                detail={"comments": comments},
            )
        except Exception as e:
            logging.warning(str(e), exc_info=True)

    out = {"status": updated.status.value, "request_id": updated.request_id}
    # 为什么：默认路径 — approvals.reject 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        meta = updated.metadata if isinstance(getattr(updated, "metadata", None), dict) else {}
        sid = str(
            (request or {}).get("session_id")
            or meta.get("session_id")
            or meta.get("run_id")
            or request_id
        )
        note_external_resume(
            sid,
            source="platform.approvals.reject",
            run_id=str(meta.get("run_id") or request_id),
            extra={"request_id": str(request_id), "rejected_by": str(rejected_by)},
        )
    except Exception:
        logging.debug(
            "note_external_resume failed on platform.approvals.reject",
            exc_info=True,
        )
    return out


@router.post("/approvals/{request_id}/replay", response_model=StatusResponse)
async def replay_approval(request_id: str, request: dict, http_request: Request, _auth: str = Depends(require_auth)):
    """PR-08: Approval Hub replay。

    Args:
        request_id: request 标识。
        request: FastAPI Request。
        http_request: http_request 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    mgr = _approval_mgr()
    if not mgr:
        raise HTTPException(status_code=503, detail="ApprovalManager not initialized")
    store = _store()
    r = await mgr.get_request_async(str(request_id)) if hasattr(mgr, "get_request_async") else mgr.get_request(str(request_id))
    if not r:
        raise HTTPException(status_code=404, detail="Approval request not found")

    from core.api.core_facade import RequestStatus

    if r.status not in (RequestStatus.APPROVED, RequestStatus.AUTO_APPROVED):
        change_id = None
        try:
            if store:
                lk = await store.get_change_linkages_for_approval_request_ids([str(request_id)])
                one = (lk or {}).get(str(request_id)) or {}
                change_id = one.get("change_id")
        except Exception:
            change_id = None
        raise HTTPException(
            status_code=409,
            detail=gate_error_envelope(
                code="not_approved",
                message=f"not_approved: status={r.status.value}",
                change_id=str(change_id) if change_id else None,
                approval_request_id=str(request_id),
                next_actions=[
                    x
                    for x in [
                        {"type": "open_approvals", "label": "打开审批中心", "url": ui_url("/core/approvals"), "approval_request_id": str(request_id)},
                        {"type": "open_change_control", "label": "打开变更控制台", "url": ui_url(f"/diagnostics/change-control/{change_id}")} if change_id else None,
                    ]
                    if x
                ],
            ),
        )

    op = str(r.operation or "")
    meta = r.metadata if isinstance(r.metadata, dict) else {}
    opctx = meta.get("operation_context") if isinstance(meta.get("operation_context"), dict) else {}

    # 为什么：默认路径 — approvals.replay 在已批准后、分派执行前登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(
            (request or {}).get("session_id")
            or meta.get("session_id")
            or meta.get("run_id")
            or request_id
        )
        note_external_resume(
            sid,
            source="platform.approvals.replay",
            run_id=str(meta.get("run_id") or request_id),
            extra={"operation": op, "request_id": str(request_id)},
        )
    except Exception:
        logging.debug(
            "note_external_resume failed on platform.approvals.replay",
            exc_info=True,
        )

    # Replay tool call (best-effort). Keep compatibility by reusing HarnessIntegration.
    if op.startswith("tool:"):
        tool_name = op.split(":", 1)[1]
        tool_args = opctx.get("args") if isinstance(opctx, dict) else None
        tool_args = dict(tool_args) if isinstance(tool_args, dict) else {}
        tool_args["_approval_request_id"] = str(request_id)

        ctx = {
            "tenant_id": meta.get("tenant_id"),
            "actor_id": meta.get("actor_id") or r.user_id,
            "actor_role": meta.get("actor_role"),
            "session_id": meta.get("session_id"),
            "entrypoint": "approval_hub",
            "source": "approval_hub",
        }
        payload = {"input": tool_args, "context": ctx}

        from core.api.facades.runtime_facade import get_harness
        from core.api.facades.runtime_facade import ExecutionRequest
        from core.utils.ids import new_prefixed_id

        exec_req = ExecutionRequest(
            kind="tool",
            target_id=str(tool_name),
            payload=payload,
            user_id=str(ctx.get("actor_id") or "system"),
            session_id=str(ctx.get("session_id") or DomainRouter.default_session()),
            run_id=str(meta.get("run_id") or new_prefixed_id("run")),
        )
        result = await get_harness().execute(exec_req)
        resp = wrap_execution_result_as_run_summary(result)
        return JSONResponse(status_code=200, content=resp)

    # Replay skill call (best-effort).
    if op.startswith("skill:"):
        skill_id = op.split(":", 1)[1]
        skill_args = opctx.get("args") if isinstance(opctx, dict) else None
        skill_args = dict(skill_args) if isinstance(skill_args, dict) else {}
        skill_args["_approval_request_id"] = str(request_id)

        ctx = {
            "tenant_id": meta.get("tenant_id"),
            "actor_id": meta.get("actor_id") or r.user_id,
            "actor_role": meta.get("actor_role"),
            "session_id": meta.get("session_id"),
            "entrypoint": "approval_hub",
            "source": "approval_hub",
        }
        payload = {"input": skill_args, "context": ctx}

        from core.api.facades.runtime_facade import get_harness
        from core.api.facades.runtime_facade import ExecutionRequest
        from core.utils.ids import new_prefixed_id

        exec_req = ExecutionRequest(
            kind="skill",
            target_id=str(skill_id),
            payload=payload,
            user_id=str(ctx.get("actor_id") or "system"),
            session_id=str(ctx.get("session_id") or DomainRouter.default_session()),
            run_id=str(meta.get("run_id") or new_prefixed_id("run")),
        )
        result = await get_harness().execute(exec_req)
        resp = wrap_execution_result_as_run_summary(result)
        return JSONResponse(status_code=200, content=resp)

    # Replay learning release transitions / plugin runs.
    if op in ("learning:publish_release", "learning:rollback_release"):
        candidate_id = meta.get("candidate_id")
        if not isinstance(candidate_id, str) or not candidate_id:
            raise HTTPException(status_code=400, detail="missing_candidate_id")
        if op == "learning:publish_release":
            from core.api.core_facade import publish_learning_release
            return await publish_learning_release(
                release_id=str(candidate_id),
                request={"require_approval": True, "approval_request_id": str(request_id), "user_id": r.user_id},
                http_request=http_request,
            )
        from core.api.core_facade import rollback_learning_release
        return await rollback_learning_release(
            release_id=str(candidate_id),
            request={"require_approval": True, "approval_request_id": str(request_id), "user_id": r.user_id},
            http_request=http_request,
        )

    if op == "plugin:run":
        plugin_id = meta.get("plugin_id")
        if not isinstance(plugin_id, str) or not plugin_id:
            raise HTTPException(status_code=400, detail="missing_plugin_id")
        from core.api.core_facade import run_plugin_action
        return await run_plugin_action(
            plugin_id=str(plugin_id),
            action="run",
            request={
                "approval_request_id": str(request_id),
                "run_id": meta.get("run_id"),
                "input": meta.get("input") or {},
                "session_id": meta.get("session_id"),
            },
            http_request=http_request,
        )

    # Replay gate policy apply (productized governance)
    if op == "gate_policy:apply":
        change_id = str(opctx.get("change_id") or meta.get("change_id") or "")
        if not change_id:
            raise HTTPException(status_code=400, detail="missing_change_id")
        from api.routers.gate_policies import apply_gate_policy_change

        return await apply_gate_policy_change(
            change_id=str(change_id),
            request={"approval_request_id": str(request_id)},
            http_request=http_request,
        )

    # Replay config publish/rollback (skill schema / permissions catalog).
    if op in ("config:publish", "config:rollback"):
        from core.api.core_facade import ConfigRegistryKey, get_config_registry_store

        if not isinstance(opctx, dict):
            raise HTTPException(status_code=400, detail="missing_operation_context")
        asset_type = str(opctx.get("asset_type") or "")
        scope = str(opctx.get("scope") or "workspace").strip().lower()
        tenant_id = str(opctx.get("tenant_id") or meta.get("tenant_id") or DomainRouter.default_tenant())
        channel = str(opctx.get("channel") or "stable").strip().lower()
        version = str(opctx.get("version") or "") or None
        to_version = str(opctx.get("to_version") or "") or None
        payload0 = opctx.get("payload")
        note = opctx.get("note") or ("approved_publish" if op == "config:publish" else "approved_rollback")
        change_id = str(opctx.get("change_id") or meta.get("change_id") or "")
        if not asset_type:
            raise HTTPException(status_code=400, detail="missing_asset_type")
        if channel not in ("stable", "canary"):
            channel = "stable"

        store2 = get_config_registry_store()
        key = ConfigRegistryKey(asset_type=asset_type, scope=scope, tenant_id=tenant_id, channel=channel)
        actor = str(meta.get("actor_id") or r.user_id or "admin")
        payload2 = payload0
        if op == "config:rollback":
            tv = to_version or version
            if tv:
                item = await store2.get_asset(asset_type=str(asset_type), scope=scope, tenant_id=tenant_id, version=str(tv))
                if item and "payload" in item:
                    payload2 = item.get("payload")
                    version = str(tv)
            v2 = await store2.publish(key=key, payload=payload2, actor=actor, note=str(note) if note else None, version=version)
        else:
            v2 = await store2.publish(key=key, payload=payload2, actor=actor, note=str(note) if note else None, version=version)

        # Emit a change control event (published) - best-effort
        try:
            storex = _store()
            if storex and change_id:
                await storex.add_syscall_event(
                    {
                        "trace_id": None,
                        "span_id": None,
                        "run_id": None,
                        "tenant_id": tenant_id,
                        "kind": "changeset",
                        "name": "config_publish_applied" if op == "config:publish" else "config_rollback_applied",
                        "status": "published" if op == "config:publish" else "rolled_back",
                        "args": {"asset_type": asset_type, "scope": scope, "channel": channel, "tenant_id": tenant_id, "to_version": v2, "note": note},
                        "result": {"version": v2},
                        "target_type": "change",
                        "target_id": change_id,
                        "user_id": actor,
                        "session_id": None,
                        "approval_request_id": str(request_id),
                    }
                )
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        return {
            "status": "published" if op == "config:publish" else "rolled_back",
            "asset_type": asset_type,
            "scope": scope,
            "tenant_id": tenant_id,
            "channel": channel,
            "version": v2,
            "approval_request_id": str(request_id),
        }

    raise HTTPException(status_code=400, detail=f"unsupported_operation:{op}")
