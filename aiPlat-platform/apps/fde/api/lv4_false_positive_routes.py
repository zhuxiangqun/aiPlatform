"""FDE N08 Lv4 误报门 — 薄路由，经 CoreFacade。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(tags=["fde-lv4-false-positive"])


class EvalBody(BaseModel):
    """Lv4 误报门评估。"""

    action_id: str = Field(..., min_length=1)
    total: int = Field(..., ge=0)
    false_positives: int = Field(..., ge=0)
    rollback_action_id: Optional[str] = None
    fp_rate_max: float = Field(0.005, gt=0.0, le=1.0)
    min_samples: Optional[int] = Field(None, ge=1)


class GateBody(BaseModel):
    """门槛门探针。"""

    suite: Optional[Dict[str, Any]] = None


@router.post("/lv4-false-positive/evaluate")
async def evaluate_lv4_fp_gate_route(body: EvalBody = Body(...)):
    """评估 Lv4 误报门。

    Args:
        body: 样本与回滚配置。
    """
    from core.api.core_facade import evaluate_lv4_false_positive

    try:
        out = evaluate_lv4_false_positive(
            action_id=body.action_id,
            total=body.total,
            false_positives=body.false_positives,
            rollback_action_id=body.rollback_action_id,
            fp_rate_max=body.fp_rate_max,
            min_samples=body.min_samples,
        )
        # 为什么：默认路径 — lv4 false-positive evaluate 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            rid = str(
                (out or {}).get("run_id")
                or (out or {}).get("evaluation_id")
                or ""
            ) if isinstance(out, dict) else ""
            sid = str(
                getattr(body, "session_id", None)
                or rid
                or f"lv4-fp-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="fde.lv4_false_positive.evaluate",
                run_id=rid,
                extra={"action_id": str(body.action_id or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on fde.lv4_false_positive.evaluate",
                exc_info=True,
            )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/lv4-false-positive/suite")
async def run_lv4_false_positive_suite_route():
    """运行 Lv4 误报门套件。"""
    from core.api.core_facade import run_lv4_false_positive_gate_suite

    return run_lv4_false_positive_gate_suite()


@router.post("/lv4-false-positive/gate")
async def evaluate_lv4_false_positive_gate_route(
    body: GateBody = Body(default_factory=GateBody),
):
    """Lv4 误报门门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_lv4_false_positive_gate,
        run_lv4_false_positive_gate_suite,
    )

    suite = body.suite
    if suite is None:
        suite = run_lv4_false_positive_gate_suite()
    return evaluate_lv4_false_positive_gate(suite)


class BoundedAutoCloseBody(BaseModel):
    """N08 residual / 产品面：有界 Lv4 auto-close 评估。"""

    action_id: str = Field(..., min_length=1)
    total: int = Field(..., ge=0)
    false_positives: int = Field(..., ge=0)
    rollback_action_id: str = ""
    risk_level: str = "low"
    action_level: str = "lv4_auto_close"
    fp_rate_max: float = Field(0.005, gt=0.0, le=1.0)
    min_samples: Optional[int] = Field(None, ge=1)
    approval_attested: bool = False
    kill_switch_clear: bool = False


@router.post("/lv4-auto-close/evaluate")
async def evaluate_bounded_lv4_auto_close_route(
    body: BoundedAutoCloseBody = Body(...),
):
    """N08 residual：有界 Lv4 auto-close（非全量；certified 恒假）。

    Args:
        body: 样本与风险/阶梯约束。
    """
    from core.api.core_facade import evaluate_bounded_lv4_auto_close

    out = evaluate_bounded_lv4_auto_close(
        action_id=body.action_id,
        total=body.total,
        false_positives=body.false_positives,
        rollback_action_id=body.rollback_action_id,
        risk_level=body.risk_level,
        action_level=body.action_level,
        fp_rate_max=body.fp_rate_max,
        min_samples=body.min_samples,
    )
    if out.get("status") == "invalid":
        raise HTTPException(status_code=400, detail=out.get("error") or "invalid")
    # 为什么：默认路径 — lv4 auto-close evaluate 登记 Session
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        rid = str(
            (out or {}).get("run_id")
            or (out or {}).get("evaluation_id")
            or ""
        ) if isinstance(out, dict) else ""
        sid = str(
            getattr(body, "session_id", None)
            or rid
            or f"lv4-ac-{_uuid.uuid4().hex[:12]}"
        )
        note_external_resume(
            sid,
            source="fde.lv4_auto_close.evaluate",
            run_id=rid,
            extra={"action_id": str(body.action_id or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.lv4_auto_close.evaluate",
            exc_info=True,
        )
    return out


@router.post("/lv4-auto-close/suite")
async def run_bounded_lv4_auto_close_suite_route():
    """N08 residual：有界 Lv4 auto-close 套件。"""
    from core.api.core_facade import run_bounded_lv4_auto_close_suite

    return run_bounded_lv4_auto_close_suite()


@router.post("/lv4-auto-close/gate")
async def evaluate_bounded_lv4_auto_close_gate_route(
    body: GateBody = Body(default_factory=GateBody),
):
    """N08 residual：有界 Lv4 auto-close 门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_bounded_lv4_auto_close_gate,
        run_bounded_lv4_auto_close_suite,
    )

    suite = body.suite
    if suite is None:
        suite = run_bounded_lv4_auto_close_suite()
    return evaluate_bounded_lv4_auto_close_gate(suite)


@router.post("/lv4-auto-close/product/evaluate")
async def evaluate_bounded_lv4_auto_close_product_route(
    body: BoundedAutoCloseBody = Body(...),
):
    """N08 产品面：有界 Lv4 auto-close（low|medium+审批；非全量；certified 恒假）。

    Args:
        body: 样本与风险/阶梯/审批/急停声明。
    """
    from core.api.core_facade import evaluate_bounded_lv4_auto_close_product

    out = evaluate_bounded_lv4_auto_close_product(
        action_id=body.action_id,
        total=body.total,
        false_positives=body.false_positives,
        rollback_action_id=body.rollback_action_id,
        risk_level=body.risk_level,
        action_level=body.action_level,
        fp_rate_max=body.fp_rate_max,
        min_samples=body.min_samples,
        approval_attested=body.approval_attested,
        kill_switch_clear=body.kill_switch_clear,
    )
    if out.get("status") == "invalid":
        raise HTTPException(status_code=400, detail=out.get("error") or "invalid")
    # 为什么：默认路径 — lv4 auto-close product evaluate 登记 Session
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        rid = str(
            (out or {}).get("run_id")
            or (out or {}).get("evaluation_id")
            or ""
        ) if isinstance(out, dict) else ""
        sid = str(
            getattr(body, "session_id", None)
            or rid
            or f"lv4-ac-p-{_uuid.uuid4().hex[:12]}"
        )
        note_external_resume(
            sid,
            source="fde.lv4_auto_close.product_evaluate",
            run_id=rid,
            extra={"action_id": str(body.action_id or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.lv4_auto_close.product_evaluate",
            exc_info=True,
        )
    return out


@router.post("/lv4-auto-close/product/suite")
async def run_bounded_lv4_auto_close_product_suite_route():
    """N08 产品面：有界 Lv4 auto-close 套件。"""
    from core.api.core_facade import run_bounded_lv4_auto_close_product_suite

    return run_bounded_lv4_auto_close_product_suite()


@router.post("/lv4-auto-close/product/gate")
async def evaluate_bounded_lv4_auto_close_product_gate_route(
    body: GateBody = Body(default_factory=GateBody),
):
    """N08 产品面：有界 Lv4 auto-close 门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_bounded_lv4_auto_close_product_gate,
        run_bounded_lv4_auto_close_product_suite,
    )

    suite = body.suite
    if suite is None:
        suite = run_bounded_lv4_auto_close_product_suite()
    return evaluate_bounded_lv4_auto_close_product_gate(suite)
