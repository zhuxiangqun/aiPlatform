"""learning_misc：模块接口。"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Dict, Annotated, Optional, Any

from fastapi import APIRouter, Depends, HTTPException, Request

from core.api.deps import actor_from_http
from core.api.core_facade import KernelRuntime
from core.api.core_facade import get_kernel_runtime
from apps.common_schemas import StatusResponse, ListResponse, ItemResponse

router = APIRouter()

RuntimeDep = Annotated[Optional[KernelRuntime], Depends(get_kernel_runtime)]


def _store(rt: Optional[KernelRuntime]):
    return getattr(rt, "execution_store", None) if rt else None


def _approval_mgr(rt: Optional[KernelRuntime]):
    return getattr(rt, "approval_manager", None) if rt else None


# ==================== Learning artifacts ====================


@router.get("/learning/artifacts", response_model=ItemResponse)
async def list_learning_artifacts(
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    kind: Optional[str] = None,
    status: Optional[str] = None,
    trace_id: Optional[str] = None,
    run_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    rt: RuntimeDep = None,
):
    """List learning_artifacts stored in ExecutionStore.

    Args:
        target_type: target_type 参数。
        target_id: target 标识。
        kind: kind 参数。
        status: status 参数。
        trace_id: trace 标识。
        run_id: 运行 ID。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    return await store.list_learning_artifacts(
        target_type=target_type,
        target_id=target_id,
        kind=kind,
        status=status,
        trace_id=trace_id,
        run_id=run_id,
        limit=limit,
        offset=offset,
    )


@router.get("/learning/artifacts/{artifact_id}", response_model=ItemResponse)
async def get_learning_artifact(artifact_id: str, rt: RuntimeDep = None):
    """获取 learning_artifact。

    Args:
        artifact_id: artifact 标识。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    art = await store.get_learning_artifact(artifact_id)
    if not art:
        raise HTTPException(status_code=404, detail="artifact_not_found")
    return art


@router.post("/learning/artifacts/{artifact_id}/status", response_model=StatusResponse)
async def set_learning_artifact_status(artifact_id: str, request: dict, rt: RuntimeDep = None):
    """Update artifact status + merge metadata (status transitions only).

    Args:
        artifact_id: artifact 标识。
        request: FastAPI Request。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    from core.learning.manager import LearningManager

    status = (request or {}).get("status")
    if not isinstance(status, str) or not status:
        raise HTTPException(status_code=400, detail="missing_status")
    metadata_update = (request or {}).get("metadata_update") if isinstance((request or {}).get("metadata_update"), dict) else {}
    mgr = LearningManager(execution_store=store)
    await mgr.set_artifact_status(artifact_id=artifact_id, status=status, metadata_update=metadata_update)
    out = {"status": "ok", "artifact_id": artifact_id, "new_status": status}
    # 为什么：默认路径 — learning artifact status 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str((request or {}).get("session_id") or artifact_id)
        note_external_resume(
            sid,
            source="learning.artifacts.status",
            run_id=str(artifact_id),
            extra={"new_status": str(status)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on learning.artifacts.status",
            exc_info=True,
        )
    return out


# ==================== Release rollouts / metrics snapshots ====================


@router.get("/learning/rollouts", response_model=ItemResponse)
async def list_release_rollouts(
    http_request: Request,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    rt: RuntimeDep = None,
):
    """列出 release_rollouts。

    Args:
        http_request: http_request 参数。
        target_type: target_type 参数。
        target_id: target 标识。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    actor0 = actor_from_http(http_request, None)
    tid = actor0.get("tenant_id")
    return await store.list_release_rollouts(tenant_id=str(tid) if tid else None, target_type=target_type, target_id=target_id, limit=limit, offset=offset)


@router.put("/learning/rollouts", response_model=StatusResponse)
async def upsert_release_rollout(request: dict, http_request: Request, rt: RuntimeDep = None):
    """upsert_release_rollout。

    Args:
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    actor0 = actor_from_http(http_request, request if isinstance(request, dict) else None)
    tid = actor0.get("tenant_id")
    if not tid:
        raise HTTPException(status_code=400, detail="tenant_id required")
    target_type = (request or {}).get("target_type")
    target_id = (request or {}).get("target_id")
    candidate_id = (request or {}).get("candidate_id")
    if not target_type or not target_id or not candidate_id:
        raise HTTPException(status_code=400, detail="target_type,target_id,candidate_id required")
    rr = await store.upsert_release_rollout(
        tenant_id=str(tid),
        target_type=str(target_type),
        target_id=str(target_id),
        candidate_id=str(candidate_id),
        mode=str((request or {}).get("mode") or "percentage"),
        percentage=(request or {}).get("percentage"),
        include_actor_ids=(request or {}).get("include_actor_ids"),
        exclude_actor_ids=(request or {}).get("exclude_actor_ids"),
        enabled=bool((request or {}).get("enabled", True)),
        metadata=(request or {}).get("metadata") if isinstance((request or {}).get("metadata"), dict) else None,
    )
    out = {"status": "ok", "rollout": rr}
    # 为什么：默认路径 — learning rollout upsert 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str((request or {}).get("session_id") or candidate_id)
        note_external_resume(
            sid,
            source="learning.rollouts.upsert",
            run_id=sid,
            extra={"target_type": str(target_type), "target_id": str(target_id)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on learning.rollouts.upsert",
            exc_info=True,
        )
    return out


@router.delete("/learning/rollouts", response_model=StatusResponse)
async def delete_release_rollout(request: dict, http_request: Request, rt: RuntimeDep = None):
    """删除 release_rollout。

    Args:
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    actor0 = actor_from_http(http_request, request if isinstance(request, dict) else None)
    tid = actor0.get("tenant_id")
    if not tid:
        raise HTTPException(status_code=400, detail="tenant_id required")
    target_type = (request or {}).get("target_type")
    target_id = (request or {}).get("target_id")
    if not target_type or not target_id:
        raise HTTPException(status_code=400, detail="target_type,target_id required")
    ok = await store.delete_release_rollout(tenant_id=str(tid), target_type=str(target_type), target_id=str(target_id))
    out = {"status": "deleted" if ok else "not_found"}
    # 为什么：默认路径 — learning rollout delete 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str((request or {}).get("session_id") or target_id)
        note_external_resume(
            sid,
            source="learning.rollouts.delete",
            run_id=sid,
            extra={
                "target_type": str(target_type),
                "target_id": str(target_id),
                "found": bool(ok),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on learning.rollouts.delete",
            exc_info=True,
        )
    return out


@router.post("/learning/releases/{candidate_id}/metrics/snapshots", response_model=StatusResponse)
async def add_release_metric_snapshot(candidate_id: str, request: dict, http_request: Request, rt: RuntimeDep = None):
    """add_release_metric_snapshot。

    Args:
        candidate_id: candidate 标识。
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    actor0 = actor_from_http(http_request, request if isinstance(request, dict) else None)
    tid = actor0.get("tenant_id")
    metric_key = (request or {}).get("metric_key")
    value = (request or {}).get("value")
    if not metric_key or value is None:
        raise HTTPException(status_code=400, detail="metric_key and value are required")
    try:
        val = float(value)
    except Exception:
        raise HTTPException(status_code=400, detail="value must be number")
    rec = await store.add_release_metric_snapshot(
        tenant_id=str(tid) if tid else None,
        candidate_id=str(candidate_id),
        metric_key=str(metric_key),
        value=val,
        window_start=(request or {}).get("window_start"),
        window_end=(request or {}).get("window_end"),
        metadata=(request or {}).get("metadata") if isinstance((request or {}).get("metadata"), dict) else None,
    )
    # 为什么：默认路径 — release metric snapshot 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(candidate_id)
        note_external_resume(
            sid,
            source="learning.releases.metrics_snapshot",
            run_id=sid,
            extra={"metric_key": str(metric_key)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on learning.releases.metrics_snapshot",
            exc_info=True,
        )
    return {"status": "created", "snapshot": rec}


@router.get("/learning/releases/{candidate_id}/metrics/snapshots", response_model=ItemResponse)
async def list_release_metric_snapshots(
    candidate_id: str,
    http_request: Request,
    metric_key: Optional[str] = None,
    limit: int = 200,
    offset: int = 0,
    rt: RuntimeDep = None,
):
    """列出 release_metric_snapshots。

    Args:
        candidate_id: candidate 标识。
        http_request: http_request 参数。
        metric_key: metric_key 参数。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    actor0 = actor_from_http(http_request, None)
    tid = actor0.get("tenant_id")
    return await store.list_release_metric_snapshots(tenant_id=str(tid) if tid else None, candidate_id=str(candidate_id), metric_key=metric_key, limit=limit, offset=offset)


@router.post("/learning/releases/expire", response_model=StatusResponse)
async def expire_releases(request: dict, rt: RuntimeDep = None):
    """Expire published release candidates based on metadata.expires_at (offline status transitions only).

    Args:
        request: FastAPI Request。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    from core.learning.manager import LearningManager

    mgr = LearningManager(execution_store=store)
    now = float((request or {}).get("now") or time.time())
    dry_run = bool((request or {}).get("dry_run", False))
    target_type = (request or {}).get("target_type")
    target_id = (request or {}).get("target_id")

    res = await store.list_learning_artifacts(target_type=target_type, target_id=target_id, kind="release_candidate", status="published", limit=2000, offset=0)
    items = res.get("items") or []
    rolled_back = []
    kept = []
    for cand in items:
        meta = cand.get("metadata") if isinstance(cand.get("metadata"), dict) else {}
        exp = meta.get("expires_at")
        try:
            exp_ts = float(exp) if exp is not None else None
        except Exception:
            exp_ts = None
        if exp_ts is None or exp_ts > now:
            kept.append(cand.get("artifact_id"))
            continue
        cid = cand.get("artifact_id")
        if not isinstance(cid, str) or not cid:
            continue
        if dry_run:
            rolled_back.append(cid)
            continue
        await mgr.set_artifact_status(artifact_id=cid, status="rolled_back", metadata_update={"rolled_back_via": "expire_releases", "rolled_back_at": now})
        rolled_back.append(cid)

    # 为什么：默认路径 — learning releases expire 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(target_id or target_type or "learning-expire")
        note_external_resume(
            sid,
            source="learning.releases.expire",
            run_id=sid,
            extra={"dry_run": dry_run, "rolled_back": len(rolled_back)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on learning.releases.expire",
            exc_info=True,
        )
    return {"now": now, "dry_run": dry_run, "rolled_back": rolled_back, "kept": kept}


# ==================== Auto rollback / approvals cleanup ====================


@router.post("/learning/auto-rollback/regression", response_model=StatusResponse)
async def api_auto_rollback_regression(request: dict, rt: RuntimeDep = None):
    """HTTP wrapper for auto-rollback-regression (offline) used by management plane.

    Args:
        request: FastAPI Request。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    approval_mgr = _approval_mgr(rt)
    if not approval_mgr:
        raise HTTPException(status_code=503, detail="ApprovalManager not initialized")
    from core.learning.autorollback import auto_rollback_regression

    agent_id = (request or {}).get("agent_id")
    if not isinstance(agent_id, str) or not agent_id:
        raise HTTPException(status_code=400, detail="missing_agent_id")

    out = await auto_rollback_regression(
        store=store,
        approval_manager=approval_mgr,
        agent_id=agent_id,
        candidate_id=(request or {}).get("candidate_id"),
        baseline_candidate_id=(request or {}).get("baseline_candidate_id"),
        current_window=int((request or {}).get("current_window", 50) or 50),
        baseline_window=int((request or {}).get("baseline_window", 50) or 50),
        min_samples=int((request or {}).get("min_samples", 10) or 10),
        error_rate_delta_threshold=float((request or {}).get("error_rate_delta_threshold", 0.1) or 0.1),
        avg_duration_delta_threshold=(float((request or {}).get("avg_duration_delta_threshold")) if (request or {}).get("avg_duration_delta_threshold") is not None else None),
        link_baseline=bool((request or {}).get("link_baseline", False)),
        max_linked_evidence=int((request or {}).get("max_linked_evidence", 200) or 200),
        require_approval=bool((request or {}).get("require_approval", False)),
        approval_request_id=(request or {}).get("approval_request_id"),
        user_id=(request or {}).get("user_id") or "system",
        dry_run=bool((request or {}).get("dry_run", False)),
        now=(float((request or {}).get("now")) if (request or {}).get("now") is not None else None),
    )
    # 为什么：默认路径 — learning auto-rollback regression 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(
            (request or {}).get("session_id")
            or (request or {}).get("candidate_id")
            or agent_id
        )
        note_external_resume(
            sid,
            source="learning.auto_rollback.regression",
            run_id=sid,
            extra={"agent_id": agent_id, "dry_run": bool((request or {}).get("dry_run", False))},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on learning.auto_rollback.regression",
            exc_info=True,
        )
    return out


@router.post("/learning/approvals/cleanup-rollback-approvals", response_model=StatusResponse)
async def api_cleanup_rollback_approvals(request: dict, rt: RuntimeDep = None):
    """HTTP wrapper for cleanup-rollback-approvals.

    Args:
        request: FastAPI Request。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    approval_mgr = _approval_mgr(rt)
    if not approval_mgr:
        raise HTTPException(status_code=503, detail="ApprovalManager not initialized")
    from core.learning.autorollback import cleanup_rollback_approvals

    out = await cleanup_rollback_approvals(
        store=store,
        approval_manager=approval_mgr,
        now=(float((request or {}).get("now")) if (request or {}).get("now") is not None else None),
        dry_run=bool((request or {}).get("dry_run", False)),
        user_id=(request or {}).get("user_id"),
        candidate_id=(request or {}).get("candidate_id"),
        page_size=int((request or {}).get("page_size", 500) or 500),
    )
    # 为什么：默认路径 — learning cleanup-rollback-approvals 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(
            (request or {}).get("session_id")
            or (request or {}).get("candidate_id")
            or "cleanup-rollback"
        )
        note_external_resume(
            sid,
            source="learning.approvals.cleanup_rollback",
            run_id=sid,
            extra={"dry_run": bool((request or {}).get("dry_run", False))},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on learning.approvals.cleanup_rollback",
            exc_info=True,
        )
    return out
