"""jobs：评测服务模块。

职责：见同目录 README / 调用方。
"""

from __future__ import annotations

from core.harness.knowledge.domain_router import DomainRouter

import logging
import time
from typing import Dict, Optional, Any

from fastapi import APIRouter, HTTPException

from core.api.core_facade import get_kernel_runtime  # P0-A2: 经 CoreFacade
from core.management.job_scheduler import next_run_from_cron
from core.schemas_jobs import JobCreateRequest, JobUpdateRequest


router = APIRouter()


def _rt():
    return get_kernel_runtime()


def _store():
    rt = _rt()
    return getattr(rt, "execution_store", None) if rt else None


def _scheduler():
    rt = _rt()
    return getattr(rt, "job_scheduler", None) if rt else None


# ==================== Jobs / Cron (Roadmap-3) ====================


@router.get("/jobs", response_model=Dict[str, Any])
async def list_jobs(limit: int = 100, offset: int = 0, enabled: Optional[bool] = None):
    """列出 jobs。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
        enabled: 是否启用。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    return await store.list_jobs(limit=limit, offset=offset, enabled=enabled)


@router.post("/jobs", response_model=Dict[str, Any])
async def create_job(request: JobCreateRequest):
    """创建 job。

    Args:
        request: request 参数。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    now = time.time()
    try:
        next_run = next_run_from_cron(request.cron, from_ts=now) if request.enabled else None
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid cron: {e}")
    job = await store.create_job(
        {
            "name": request.name,
            "enabled": request.enabled,
            "cron": request.cron,
            "timezone": request.timezone,
            "kind": request.kind,
            "target_id": request.target_id,
            "user_id": request.user_id or "system",
            "session_id": request.session_id or DomainRouter.default_session(),
            "payload": request.payload or {},
            "options": request.options or {},
            "delivery": request.delivery or {},
            "next_run_at": next_run,
        }
    )
    # 为什么：默认路径 — jobs create 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str((job or {}).get("id") or (job or {}).get("job_id") or "")
        if sid:
            note_external_resume(
                sid,
                source="jobs.create",
                run_id=sid,
                extra={"kind": str(request.kind or "")},
            )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on jobs.create",
            exc_info=True,
        )
    return job


@router.get("/jobs/{job_id}", response_model=Dict[str, Any])
async def get_job(job_id: str):
    """获取 job。

    Args:
        job_id: job 标识。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    job = await store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.put("/jobs/{job_id}", response_model=Dict[str, Any])
async def update_job(job_id: str, request: JobUpdateRequest):
    """update_job。

    Args:
        job_id: job 标识。
        request: request 参数。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    patch = request.model_dump(exclude_unset=True)
    try:
        existing = await store.get_job(job_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Job not found")
        enabled = bool(patch.get("enabled")) if "enabled" in patch else bool(existing.get("enabled"))
        cron = str(patch.get("cron") or existing.get("cron") or "* * * * *")
        if enabled:
            patch["next_run_at"] = next_run_from_cron(cron, from_ts=time.time())
        else:
            patch["next_run_at"] = None
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid cron: {e}")

    updated = await store.update_job(job_id, patch)
    if not updated:
        raise HTTPException(status_code=404, detail="Job not found")
    # 为什么：默认路径 — jobs update 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(job_id)
        note_external_resume(
            sid,
            source="jobs.update",
            run_id=sid,
            extra={"keys": sorted(str(k) for k in patch.keys())[:20]},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on jobs.update",
            exc_info=True,
        )
    return updated


@router.delete("/jobs/{job_id}", response_model=Dict[str, Any])
async def delete_job(job_id: str):
    """删除 job。

    Args:
        job_id: job 标识。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    ok = await store.delete_job(job_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Job not found")
    # 为什么：默认路径 — jobs delete 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(job_id)
        note_external_resume(
            sid,
            source="jobs.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on jobs.delete",
            exc_info=True,
        )
    return {"status": "deleted", "job_id": job_id}


@router.post("/jobs/{job_id}/enable", response_model=Dict[str, Any])
async def enable_job(job_id: str):
    """enable_job。

    Args:
        job_id: job 标识。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    job = await store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    next_run = next_run_from_cron(str(job.get("cron") or "* * * * *"), from_ts=time.time())
    updated = await store.update_job(job_id, {"enabled": True, "next_run_at": next_run})
    # 为什么：默认路径 — jobs enable 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(job_id)
        note_external_resume(
            sid,
            source="jobs.enable",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on jobs.enable",
            exc_info=True,
        )
    return updated


@router.post("/jobs/{job_id}/disable", response_model=Dict[str, Any])
async def disable_job(job_id: str):
    """disable_job。

    Args:
        job_id: job 标识。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    updated = await store.update_job(job_id, {"enabled": False, "next_run_at": None})
    if not updated:
        raise HTTPException(status_code=404, detail="Job not found")
    # 为什么：默认路径 — jobs disable 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(job_id)
        note_external_resume(
            sid,
            source="jobs.disable",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on jobs.disable",
            exc_info=True,
        )
    return updated


@router.post("/jobs/{job_id}/run", response_model=Dict[str, Any])
async def run_job_now(job_id: str):
    """执行 job_now。

    Args:
        job_id: job 标识。
    """
    scheduler = _scheduler()
    if not scheduler:
        raise HTTPException(status_code=503, detail="JobScheduler not running")
    try:
        res = await scheduler.run_job_once(job_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))

    # 为什么：默认路径 — jobs.run 登记 Session（与 scheduler 内 mint 对齐；无 Pipeline 时 note 静默）
    try:
        from core.api.core_facade import note_external_resume
        from core.harness.utils.execute_session import mint_execute_session_id

        sid = mint_execute_session_id(
            kind="job",
            target_id=str(job_id),
            session_id=(res or {}).get("session_id") if isinstance(res, dict) else None,
        )
        note_external_resume(
            str(sid or ""),
            source="jobs.run",
            run_id=str(
                (res or {}).get("run_id")
                or (res or {}).get("id")
                or ""
            )
            if isinstance(res, dict)
            else "",
            extra={"job_id": str(job_id)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on jobs.run",
            exc_info=True,
        )
    return res


@router.get("/jobs/{job_id}/runs/{run_id}", response_model=Dict[str, Any])
async def get_job_run(job_id: str, run_id: str):
    """获取 job_run。

    Args:
        job_id: job 标识。
        run_id: 运行 ID。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    run = await store.get_job_run(run_id)
    if not run or str(run.get("job_id")) != str(job_id):
        raise HTTPException(status_code=404, detail="Job run not found")
    return run


@router.get("/jobs/{job_id}/runs", response_model=Dict[str, Any])
async def list_job_runs(job_id: str, limit: int = 100, offset: int = 0):
    """列出 job_runs。

    Args:
        job_id: job 标识。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    return await store.list_job_runs(job_id=job_id, limit=limit, offset=offset)


@router.get("/jobs/dlq", response_model=Dict[str, Any])
async def list_job_delivery_dlq(status: Optional[str] = None, job_id: Optional[str] = None, limit: int = 100, offset: int = 0):
    """列出 job_delivery_dlq。

    Args:
        status: 状态。
        job_id: job 标识。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    return await store.list_job_delivery_dlq(status=status, job_id=job_id, limit=limit, offset=offset)


@router.post("/jobs/dlq/{dlq_id}/retry", response_model=Dict[str, Any])
async def retry_job_delivery_dlq(dlq_id: str):
    """retry_job_delivery_dlq。

    Args:
        dlq_id: dlq 标识。
    """
    scheduler = _scheduler()
    if not scheduler:
        raise HTTPException(status_code=503, detail="JobScheduler not running")
    try:
        res = await scheduler.retry_dlq_delivery(dlq_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))

    # 为什么：默认路径 — jobs.dlq.retry 登记 Session
    try:
        from core.api.core_facade import note_external_resume
        from core.harness.utils.execute_session import mint_execute_session_id

        sid = mint_execute_session_id(
            kind="job-dlq",
            target_id=str(dlq_id),
            session_id=(res or {}).get("session_id") if isinstance(res, dict) else None,
        )
        note_external_resume(
            str(sid or ""),
            source="jobs.dlq.retry",
            run_id=str(
                (res or {}).get("run_id")
                or (res or {}).get("id")
                or ""
            )
            if isinstance(res, dict)
            else "",
            extra={"dlq_id": str(dlq_id)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on jobs.dlq.retry",
            exc_info=True,
        )
    return res


@router.delete("/jobs/dlq/{dlq_id}", response_model=Dict[str, Any])
async def delete_job_delivery_dlq(dlq_id: str):
    """删除 job_delivery_dlq。

    Args:
        dlq_id: dlq 标识。
    """
    store = _store()
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    ok = await store.delete_job_delivery_dlq_item(dlq_id)
    if not ok:
        raise HTTPException(status_code=404, detail="DLQ item not found")
    # 为什么：默认路径 — jobs.dlq.delete 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(dlq_id)
        note_external_resume(
            sid,
            source="jobs.dlq.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on jobs.dlq.delete",
            exc_info=True,
        )
    return {"status": "deleted", "dlq_id": dlq_id}
