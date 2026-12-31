"""guard：模块接口。"""

from __future__ import annotations

import os
from typing import Any, Dict, Optional, Tuple

from fastapi import Request
from fastapi.responses import JSONResponse

from core.api.core_facade import (  # P0-A2: 经 CoreFacade
    PolicyDecision,
    get_kernel_runtime,
    get_policy_gate,
)
from core.schemas_run import RunStatus
from core.security.rbac import should_enforce as rbac_should_enforce
from core.utils.ids import new_prefixed_id

from .actor import actor_from_http
import logging


async def rbac_decide(
    *,
    http_request: Request,
    payload: Optional[Dict[str, Any]],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Tuple[bool, Optional[JSONResponse]]:
    """单次 RBAC 判定：返回 (allowed, deny_response)。

    warn 模式（未 enforce）下 denied 仍返回 ``(False, None)``，供调用方
    做 fail-closed（如禁用 auto_resume），避免再直调 ``rbac_check_permission``。

    Args:
        http_request: FastAPI Request。
        payload: 可选 body（身份提取）。
        action: RBAC action。
        resource_type: 资源类型。
        resource_id: 资源 ID（审计）。
        run_id: 运行 ID（审计 / 403 body）。

    Returns:
        ``(True, None)`` 允许；``(False, JSONResponse)`` enforce 拒绝；
        ``(False, None)`` warn 拒绝。
    """
    actor = actor_from_http(http_request, payload)
    # 为什么：NORM-POLICY-001 — HTTP RBAC 判定只经 PolicyGate；此处仅组装审计/403
    pr = get_policy_gate().check_http_rbac(
        actor_role=actor.get("actor_role"),
        action=action,
        resource_type=resource_type,
    )
    if pr.decision == PolicyDecision.ALLOW:
        return True, None

    rt = get_kernel_runtime()
    store = getattr(rt, "execution_store", None) if rt else None
    if store:
        try:
            await store.add_audit_log(
                action=f"rbac_{action}",
                status="denied" if rbac_should_enforce() else "warn",
                tenant_id=str(actor.get("tenant_id") or "") or None,
                actor_id=str(actor.get("actor_id") or "") or None,
                actor_role=str(actor.get("actor_role") or "") or None,
                resource_type=str(resource_type),
                resource_id=str(resource_id) if resource_id else None,
                run_id=str(run_id) if run_id else None,
                request_id=http_request.headers.get("X-AIPLAT-REQUEST-ID")
                or http_request.headers.get("x-aiplat-request-id"),
                detail={"reason": pr.reason},
            )
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    if rbac_should_enforce():
        body = {
            "ok": False,
            "run_id": str(run_id or new_prefixed_id("run")),
            "trace_id": None,
            "status": RunStatus.failed.value,
            "legacy_status": "forbidden",
            "output": None,
            "error": {
                "code": "FORBIDDEN",
                "message": "forbidden",
                "detail": {"reason": pr.reason},
            },
            "error_code": "FORBIDDEN",
            "error_message": "forbidden",
        }
        return False, JSONResponse(status_code=403, content=body)
    return False, None


async def rbac_guard(
    *,
    http_request: Request,
    payload: Optional[Dict[str, Any]],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Optional[JSONResponse]:
    """Return JSONResponse when denied under enforce mode, otherwise None.

    Args:
        http_request: http_request 参数。
        payload: 载荷 dict。
        action: action 参数。
        resource_type: resource_type 参数。
        resource_id: resource 标识。
        run_id: 运行 ID。
    """
    _allowed, deny = await rbac_decide(
        http_request=http_request,
        payload=payload,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        run_id=run_id,
    )
    return deny


# ── Rate Limiting ───────────────────────────────────────────────

import time
from collections import defaultdict

_rate_limit_store: Dict[str, list] = defaultdict(list)


def rate_limit_check(
    client_id: str,
    max_requests: int = None,
    window_seconds: int = 60,
) -> bool:
    """Simple sliding-window rate limiter. Returns True if within limit.

    Args:
        client_id: client 标识。
        max_requests: max_requests 参数。
        window_seconds: window_seconds 参数。
    """
    limit = max_requests or int(os.getenv("AIPLAT_RATE_LIMIT_PER_MINUTE", "120"))
    now = time.time()
    window = _rate_limit_store[client_id]
    # Purge old entries
    _rate_limit_store[client_id] = [t for t in window if now - t < window_seconds]
    if len(_rate_limit_store[client_id]) >= limit:
        return False
    _rate_limit_store[client_id].append(now)
    return True
