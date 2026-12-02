"""harness：评测服务模块。

职责：见同目录 README / 调用方。
"""

from __future__ import annotations

import logging
from typing import Dict, Annotated, Optional, Any

from fastapi import APIRouter, Depends, HTTPException

from core.api.core_facade import KernelRuntime  # P0-A2: 经 CoreFacade
from core.api.core_facade import get_kernel_runtime  # P0-A2: 经 CoreFacade
from core.schemas_harness import CoordinatorCreateRequest, FeedbackConfigUpdateRequest, HookCreateRequest, HookUpdateRequest

router = APIRouter()

RuntimeDep = Annotated[Optional[KernelRuntime], Depends(get_kernel_runtime)]


def _mgr(rt: Optional[KernelRuntime]):
    return getattr(rt, "harness_manager", None) if rt else None


# ==================== Harness Management ====================


@router.get("/harness/status", response_model=Dict[str, Any])
async def get_harness_status(rt: RuntimeDep = None):
    """Get harness status。

    Args:
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    status = await hm.get_status()
    return {"status": status.status, "components": status.components, "uptime_seconds": status.uptime_seconds}


@router.get("/harness/config", response_model=Dict[str, Any])
async def get_harness_config(rt: RuntimeDep = None):
    """Get harness config。

    Args:
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    config = await hm.get_config()
    return {
        "max_iterations": config.max_iterations,
        "timeout_seconds": config.timeout_seconds,
        "retry_count": config.retry_count,
        "retry_interval_seconds": config.retry_interval_seconds,
    }


@router.put("/harness/config", response_model=Dict[str, Any])
async def update_harness_config(request: dict, rt: RuntimeDep = None):
    """Update harness config。

    Args:
        request: request 参数。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    config = await hm.update_config(
        max_iterations=request.get("max_iterations"),
        timeout_seconds=request.get("timeout_seconds"),
        retry_count=request.get("retry_count"),
        retry_interval_seconds=request.get("retry_interval_seconds"),
    )
    # 为什么：默认路径 — harness config update 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = "harness.config"
        note_external_resume(
            sid,
            source="harness.config.update",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on harness.config.update",
            exc_info=True,
        )
    return {"status": "updated", "config": config}


@router.get("/harness/metrics", response_model=Dict[str, Any])
async def get_harness_metrics(rt: RuntimeDep = None):
    """Get harness metrics。

    Args:
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    metrics = await hm.get_metrics()
    return {"metrics": metrics}


@router.get("/harness/logs", response_model=Dict[str, Any])
async def get_harness_logs(limit: int = 100, rt: RuntimeDep = None):
    """Get harness logs。

    Args:
        limit: 返回条数上限。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    logs = await hm.get_execution_logs(limit=limit)
    return {
        "logs": [
            {
                "id": l.id,
                "agent": l.agent,
                "status": l.status,
                "duration_ms": l.duration_ms,
                "start_time": l.start_time.isoformat() if l.start_time else None,
                "error": l.error,
            }
            for l in logs
        ]
    }


@router.get("/harness/hooks", response_model=Dict[str, Any])
async def list_hooks(rt: RuntimeDep = None):
    """List hooks。

    Args:
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    hooks = await hm.get_hooks()
    return {
        "hooks": [{"id": h.id, "name": h.name, "type": h.type, "priority": h.priority, "enabled": h.enabled} for h in hooks]
    }


@router.post("/harness/hooks", response_model=Dict[str, Any])
async def create_hook(request: HookCreateRequest, rt: RuntimeDep = None):
    """Create hook。

    Args:
        request: request 参数。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    hook = await hm.add_hook(name=request.name, hook_type=request.type, priority=request.priority, config=request.config)
    # 为什么：默认路径 — harness hook create 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(hook.id)
        note_external_resume(
            sid,
            source="harness.hooks.create",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on harness.hooks.create",
            exc_info=True,
        )
    return {"hook_id": hook.id, "status": "created"}


@router.delete("/harness/hooks/{hook_id}", response_model=Dict[str, Any])
async def delete_hook(hook_id: str, rt: RuntimeDep = None):
    """Delete hook。

    Args:
        hook_id: hook 标识。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    success = await hm.delete_hook(hook_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Hook {hook_id} not found")
    return {"status": "deleted"}


@router.put("/harness/hooks/{hook_id}", response_model=Dict[str, Any])
async def update_hook(hook_id: str, request: HookUpdateRequest, rt: RuntimeDep = None):
    """Update hook。

    Args:
        hook_id: hook 标识。
        request: request 参数。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    hook = await hm.update_hook(hook_id, name=request.name, priority=request.priority, enabled=request.enabled, config=request.config)
    if not hook:
        raise HTTPException(status_code=404, detail=f"Hook {hook_id} not found")
    return {"status": "updated"}


@router.get("/harness/executions/{execution_id}", response_model=Dict[str, Any])
async def get_harness_execution(execution_id: str, rt: RuntimeDep = None):
    """Get harness execution。

    Args:
        execution_id: execution 标识。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    execution = await hm.get_execution(execution_id)
    if not execution:
        raise HTTPException(status_code=404, detail=f"Execution {execution_id} not found")
    return {"id": execution.id, "agent": execution.agent, "status": execution.status, "duration_ms": execution.duration_ms, "steps": execution.steps, "error": execution.error}


@router.get("/harness/coordinators", response_model=Dict[str, Any])
async def list_coordinators(rt: RuntimeDep = None):
    """List coordinators。

    Args:
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    coordinators = await hm.list_coordinators()
    return {
        "coordinators": [
            {"id": c.id, "pattern": c.pattern, "agents": c.agents, "status": c.status, "created_at": c.created_at.isoformat() if c.created_at else None}
            for c in coordinators
        ]
    }


@router.post("/harness/coordinators", response_model=Dict[str, Any])
async def create_coordinator(request: CoordinatorCreateRequest, rt: RuntimeDep = None):
    """Create coordinator。

    Args:
        request: request 参数。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    coordinator = await hm.create_coordinator(pattern=request.pattern, agents=request.agents, config=request.config)
    # 为什么：默认路径 — harness coordinator create 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(coordinator.id)
        note_external_resume(
            sid,
            source="harness.coordinators.create",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on harness.coordinators.create",
            exc_info=True,
        )
    return {"coordinator_id": coordinator.id, "status": "created"}


@router.get("/harness/coordinators/{coordinator_id}", response_model=Dict[str, Any])
async def get_coordinator(coordinator_id: str, rt: RuntimeDep = None):
    """Get coordinator。

    Args:
        coordinator_id: coordinator 标识。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    coordinator = await hm.get_coordinator(coordinator_id)
    if not coordinator:
        raise HTTPException(status_code=404, detail=f"Coordinator {coordinator_id} not found")
    return {"coordinator_id": coordinator.id, "pattern": coordinator.pattern, "agents": coordinator.agents, "status": coordinator.status, "config": coordinator.config}


@router.put("/harness/coordinators/{coordinator_id}", response_model=Dict[str, Any])
async def update_coordinator(coordinator_id: str, request: dict, rt: RuntimeDep = None):
    """Update coordinator。

    Args:
        coordinator_id: coordinator 标识。
        request: request 参数。
        rt: rt 参数。
    """
    return {"status": "updated"}


@router.delete("/harness/coordinators/{coordinator_id}", response_model=Dict[str, Any])
async def delete_coordinator(coordinator_id: str, rt: RuntimeDep = None):
    """Delete coordinator。

    Args:
        coordinator_id: coordinator 标识。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    success = await hm.delete_coordinator(coordinator_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Coordinator {coordinator_id} not found")
    return {"status": "deleted"}


@router.get("/harness/feedback/config", response_model=Dict[str, Any])
async def get_feedback_config(rt: RuntimeDep = None):
    """Get feedback config。

    Args:
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    config = await hm.get_feedback_config()
    return {"config": {"local": config.local, "push": config.push, "prod": config.prod}}


@router.put("/harness/feedback/config", response_model=Dict[str, Any])
async def update_feedback_config(request: FeedbackConfigUpdateRequest, rt: RuntimeDep = None):
    """Update feedback config。

    Args:
        request: request 参数。
        rt: rt 参数。
    """
    hm = _mgr(rt)
    if not hm:
        raise HTTPException(status_code=503, detail="HarnessManager not initialized")
    config = await hm.update_feedback_config(local=request.local, push=request.push, prod=request.prod)
    # 为什么：默认路径 — harness feedback config update 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = "harness.feedback.config"
        note_external_resume(
            sid,
            source="harness.feedback.config.update",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on harness.feedback.config.update",
            exc_info=True,
        )
    return {"status": "updated"}
