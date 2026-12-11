"""FDE 交付计划 API — 需求→实施计划生成与进度刷新（走 CoreFacade）。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query
from apps.fde.api.schemas import (
    DeliveryPlanGenerateRequest,
    DeliveryPlanHonestyLocksPatchRequest,
    DeliveryPlanRefreshRequest,
    DeliveryPlanReviewRequirementRequest,
    DeliveryPlanStepPatchRequest,
    FdeItemResponse,
)

router = APIRouter(tags=["fde-delivery-plan"])


def _snapshot_dict(snap: Any) -> Dict[str, bool]:
    """将 Pydantic snapshot 转为 dict。

    Args:
        snap: DeliveryPlanPipelineSnapshot 或 None。
    """
    if snap is None:
        return {}
    if hasattr(snap, "model_dump"):
        return dict(snap.model_dump())
    if isinstance(snap, dict):
        return snap
    return {}


@router.post("/delivery-plan/review-requirement", response_model=FdeItemResponse)
async def review_delivery_requirement(
    req: DeliveryPlanReviewRequirementRequest,
) -> FdeItemResponse:
    """生成计划前审阅需求资料（完整性/缺失/是否可作基准）。

    Args:
        req: 需求正文与客户上下文。
    """
    from core.api.core_facade import review_fde_requirement_for_delivery

    text = (req.requirement_text or "").strip()
    if len(text) < 20:
        raise HTTPException(status_code=400, detail="requirement_text too short (min 20 chars)")
    depth = (req.depth or "standard").strip().lower()
    if depth not in ("standard", "deep"):
        depth = "standard"
    data = await review_fde_requirement_for_delivery(
        requirement_text=text,
        customer_namespace=(req.customer_namespace or "").strip(),
        title=(req.title or "").strip(),
        depth=depth,
    )
    return FdeItemResponse(data=data if isinstance(data, dict) else {"result": data})


@router.post("/delivery-plan/generate", response_model=FdeItemResponse)
async def generate_delivery_plan(req: DeliveryPlanGenerateRequest) -> FdeItemResponse:
    """根据客户需求生成 FDE 实施计划（骨架+LLM 填空；LLM 失败仍返回骨架）。

    Args:
        req: 生成请求。
    """
    from core.api.core_facade import generate_fde_delivery_plan

    ns = (req.customer_namespace or "").strip()
    text = (req.requirement_text or "").strip()
    if not ns:
        raise HTTPException(status_code=400, detail="customer_namespace is required")
    if len(text) < 20:
        raise HTTPException(status_code=400, detail="requirement_text too short (min 20 chars)")
    try:
        plan = await generate_fde_delivery_plan(
            customer_namespace=ns,
            requirement_text=text,
            title=(req.title or "").strip(),
            pipeline_snapshot=_snapshot_dict(req.pipeline_snapshot),
            source_kind=(req.source_kind or "paste").strip(),
            source_filename=(req.source_filename or "").strip(),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"generate failed: {e}") from e
    # 为什么：默认路径 — delivery-plan generate 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(
            (plan.get("session_id") if isinstance(plan, dict) else None) or ns
        )
        note_external_resume(
            sid,
            source="fde.delivery_plan.generate",
            run_id=sid,
            extra={"customer_namespace": ns},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.delivery_plan.generate",
            exc_info=True,
        )
    return FdeItemResponse(data=plan if isinstance(plan, dict) else {"plan": plan})


@router.get("/delivery-plan", response_model=FdeItemResponse)
async def get_delivery_plan(
    customer_namespace: str = Query(...),
    refresh: bool = Query(False),
) -> FdeItemResponse:
    """读取已存交付计划；无计划时 data 为空对象且含 null 标记。

    Args:
        customer_namespace: 客户命名空间。
        refresh: 为 True 时仅重算已存计划进度（无 snapshot 则保持原 progress）。
    """
    from core.api.core_facade import get_fde_delivery_plan

    ns = (customer_namespace or "").strip()
    if not ns:
        raise HTTPException(status_code=400, detail="customer_namespace is required")
    try:
        plan = get_fde_delivery_plan(ns, pipeline_snapshot=None, refresh=refresh)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    if plan is None:
        return FdeItemResponse(data={"plan": None})
    return FdeItemResponse(data=plan)


@router.post("/delivery-plan/refresh", response_model=FdeItemResponse)
async def refresh_delivery_plan(req: DeliveryPlanRefreshRequest) -> FdeItemResponse:
    """按 pipeline_snapshot 重算步骤状态与完成度并落盘。

    Args:
        req: 刷新请求。
    """
    from core.api.core_facade import get_fde_delivery_plan

    ns = (req.customer_namespace or "").strip()
    if not ns:
        raise HTTPException(status_code=400, detail="customer_namespace is required")
    plan = get_fde_delivery_plan(
        ns,
        pipeline_snapshot=_snapshot_dict(req.pipeline_snapshot),
        refresh=True,
    )
    if plan is None:
        raise HTTPException(status_code=404, detail="delivery plan not found")
    try:
        import logging

        from core.api.core_facade import note_external_resume

        note_external_resume(
            ns,
            source="fde.delivery_plan.refresh",
            run_id=ns,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.delivery_plan.refresh",
            exc_info=True,
        )
    return FdeItemResponse(data=plan)


@router.patch("/delivery-plan/steps/{step_id}", response_model=FdeItemResponse)
async def patch_delivery_plan_step(
    step_id: str,
    req: DeliveryPlanStepPatchRequest,
) -> FdeItemResponse:
    """人工勾选无 auto_check 的步骤；auto 步骤返回 422。

    Args:
        step_id: 步骤 id。
        req: 勾选请求。
    """
    from core.api.core_facade import patch_fde_delivery_plan_step

    ns = (req.customer_namespace or "").strip()
    sid = (step_id or "").strip()
    if not ns:
        raise HTTPException(status_code=400, detail="customer_namespace is required")
    if not sid:
        raise HTTPException(status_code=400, detail="step_id is required")
    try:
        plan = patch_fde_delivery_plan_step(
            customer_namespace=ns,
            step_id=sid,
            manual_done=bool(req.manual_done),
            pipeline_snapshot=_snapshot_dict(req.pipeline_snapshot),
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="delivery plan not found") from None
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    try:
        import logging

        from core.api.core_facade import note_external_resume

        note_external_resume(
            ns,
            source="fde.delivery_plan.patch_step",
            run_id=ns,
            extra={"step_id": sid},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.delivery_plan.patch_step",
            exc_info=True,
        )
    return FdeItemResponse(data=plan)


@router.put("/delivery-plan/honesty-locks", response_model=FdeItemResponse)
async def put_delivery_plan_honesty_locks(
    req: DeliveryPlanHonestyLocksPatchRequest,
) -> FdeItemResponse:
    """人工修订诚实锁（宣称边界）；不重跑生成。

    Args:
        req: namespace + honesty_locks 列表（可空=清空）。
    """
    from core.api.core_facade import patch_fde_delivery_plan_honesty_locks

    ns = (req.customer_namespace or "").strip()
    if not ns:
        raise HTTPException(status_code=400, detail="customer_namespace is required")
    try:
        plan = patch_fde_delivery_plan_honesty_locks(
            customer_namespace=ns,
            honesty_locks=list(req.honesty_locks or []),
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="delivery plan not found") from None
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    try:
        import logging

        from core.api.core_facade import note_external_resume

        note_external_resume(
            ns,
            source="fde.delivery_plan.patch_honesty_locks",
            run_id=ns,
            extra={"lock_count": len(req.honesty_locks or [])},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.delivery_plan.patch_honesty_locks",
            exc_info=True,
        )
    return FdeItemResponse(data=plan)
