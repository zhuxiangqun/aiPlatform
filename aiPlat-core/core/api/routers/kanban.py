"""Kanban Task Board — REST API (A2.3 看板+Cron 定时调度).

Exposes the KanbanEngine task board via 4 endpoints so the diagnostics
center / System Overview / a future Kanban UI can read and manage tasks.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from core.harness.knowledge.domain_router import DomainRouter

router = APIRouter(tags=["kanban"])

log = logging.getLogger("aiplat.kanban")


class TaskCreate(BaseModel):
    """TaskCreate。"""
    title: str
    profile_id: str = DomainRouter.default_profile()
    description: str = ""
    priority: int = 5
    depends_on: Optional[List[str]] = None


class StatusUpdate(BaseModel):
    """StatusUpdate。"""
    to_status: str
    reason: str = ""


@router.get("/kanban/tasks", response_model=Dict[str, Any])
async def get_kanban_tasks(profile: str = Query(DomainRouter.default_profile()), status: Optional[str] = None):
    """List tasks for a profile, optionally filtered by status. Returns tasks。

    Args:
        profile: profile 参数。
        status: 状态。
    """
    from core.api.core_facade import KanbanEngine  # P0-A2: 经 CoreFacade
    kb = KanbanEngine()
    tasks = kb.list_tasks(profile, status=status)
    grouped: Dict[str, list] = {}
    for t in tasks:
        st = t.get("status", "unknown")
        grouped.setdefault(st, []).append({
            "task_id": t.get("task_id"), "title": t.get("title"),
            "status": st, "priority": t.get("priority"),
            "scheduled_at": t.get("scheduled_at"), "created_at": t.get("created_at"),
            "retry_count": t.get("retry_count"), "max_retries": t.get("max_retries"),
        })
    return {"profile": profile, "total": len(tasks), "by_status": grouped, "tasks": tasks}


@router.post("/kanban/tasks", response_model=Dict[str, Any])
async def create_kanban_task(body: TaskCreate):
    """Manually create a kanban task (for UI or admin debugging).

    Args:
        body: 请求体 dict。
    """
    from core.api.core_facade import KanbanEngine  # P0-A2: 经 CoreFacade
    kb = KanbanEngine()
    tid = kb.create_task(profile_id=body.profile_id, title=body.title,
                         description=body.description, priority=body.priority,
                         depends_on=body.depends_on)
    # 为什么：默认路径 — kanban task create 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(tid)
        note_external_resume(
            sid,
            source="kanban.tasks.create",
            run_id=sid,
            extra={"profile": str(body.profile_id)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on kanban.tasks.create",
            exc_info=True,
        )
    return {"task_id": tid, "status": "pending", "profile": body.profile_id}


@router.patch("/kanban/tasks/{task_id}/status", response_model=Dict[str, Any])
async def update_kanban_task_status(task_id: str, body: StatusUpdate):
    """Transition a task to a new status (block/retry/close).

    Args:
        task_id: task 标识。
        body: 请求体 dict。
    """
    from core.api.core_facade import KanbanEngine  # P0-A2: 经 CoreFacade
    kb = KanbanEngine()
    ok = kb.transition_task(task_id, body.to_status, reason=body.reason)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Cannot transition {task_id} → {body.to_status}")
    # 为什么：默认路径 — kanban task status transition 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(task_id)
        note_external_resume(
            sid,
            source="kanban.tasks.status",
            run_id=sid,
            extra={"to_status": str(body.to_status)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on kanban.tasks.status",
            exc_info=True,
        )
    return {"task_id": task_id, "new_status": body.to_status}


@router.get("/health/kanban", response_model=Dict[str, Any])
async def kanban_health(profile: str = Query(DomainRouter.default_profile())):
    """Kanban health summary: total/todo/blocked/overdue counts.

    Args:
        profile: profile 参数。
    """
    from core.api.core_facade import KanbanEngine  # P0-A2: 经 CoreFacade
    kb = KanbanEngine()
    all_tasks = kb.list_tasks(profile)
    counts = {"total": len(all_tasks)}
    for t in all_tasks:
        st = t.get("status", "unknown")
        counts[st] = counts.get(st, 0) + 1
    return {"profile": profile, "counts": counts, "healthy": counts.get("blocked", 0) < 5}
