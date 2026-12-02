"""FDE N18 部署侧 RBAC — 薄路由，经 CoreFacade。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(tags=["fde-deployed-rbac"])


class PermissionBody(BaseModel):
    """权限评估。"""

    role: str = Field(..., min_length=1)
    action: str = Field(..., min_length=1)
    actor_tenant: str = Field(..., min_length=1)
    target_tenant: str = Field(..., min_length=1)
    policy_json: Optional[str] = None


class GateBody(BaseModel):
    """门槛门探针。"""

    suite: Optional[Dict[str, Any]] = None


@router.post("/deployed-rbac/permission")
async def evaluate_deployed_rbac_permission_route(
    body: PermissionBody = Body(...),
):
    """评估部署侧权限。

    Args:
        body: role/action/tenants。
    """
    from core.api.core_facade import evaluate_deployed_rbac_permission

    try:
        out = evaluate_deployed_rbac_permission(
            role=body.role,
            action=body.action,
            actor_tenant=body.actor_tenant,
            target_tenant=body.target_tenant,
            policy_json=body.policy_json,
        )
        # 为什么：默认路径 — deployed-rbac permission evaluate 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            rid = str(
                (out or {}).get("run_id")
                or (out or {}).get("decision_id")
                or ""
            ) if isinstance(out, dict) else ""
            sid = str(
                getattr(body, "session_id", None)
                or rid
                or f"rbac-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="fde.deployed_rbac.evaluate_permission",
                run_id=rid,
                extra={
                    "role": str(body.role or ""),
                    "action": str(body.action or ""),
                },
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on fde.deployed_rbac.evaluate_permission",
                exc_info=True,
            )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/deployed-rbac/suite")
async def run_deployed_rbac_suite_route():
    """运行部署侧 RBAC 套件。"""
    from core.api.core_facade import run_deployed_rbac_suite

    return run_deployed_rbac_suite()


@router.post("/deployed-rbac/gate")
async def evaluate_deployed_rbac_gate_route(
    body: GateBody = Body(default_factory=GateBody),
):
    """部署侧 RBAC 门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_deployed_rbac_gate,
        run_deployed_rbac_suite,
    )

    suite = body.suite
    if suite is None:
        suite = run_deployed_rbac_suite()
    return evaluate_deployed_rbac_gate(suite)
