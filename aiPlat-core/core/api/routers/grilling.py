"""GrillingBridge API — cross-cutting requirements clarification endpoints."""

from typing import Any, Dict, Optional
from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel
import logging

router = APIRouter(prefix="/grilling", tags=["grilling"])


class StartGrillRequest(BaseModel):
    """StartGrillRequest。"""
    entry_point: str
    domain_id: str = ""
    context: Optional[Dict[str, Any]] = None


class AnswerRequest(BaseModel):
    """AnswerRequest。"""
    session_id: str
    answer: str


@router.post("/start", response_model=Dict[str, Any])
async def start_grill(req: StartGrillRequest):
    """Start a grilling clarification interview. Returns first question.

    Args:
        req: req 参数。
    """
    from core.api.core_facade import start_grilling
    result = start_grilling(req.entry_point, req.domain_id, req.context)
    # 为什么：默认路径 — grilling start 登记 Session
    try:
        from core.api.core_facade import note_external_resume
        from core.harness.utils.execute_session import mint_execute_session_id

        sid = mint_execute_session_id(
            kind="grilling",
            target_id=str(req.entry_point or "grill"),
            session_id=(result or {}).get("session_id") if isinstance(result, dict) else None,
        )
        note_external_resume(
            str(sid or ""),
            source="grilling.start",
            extra={
                "entry_point": str(req.entry_point or ""),
                "domain_id": str(req.domain_id or ""),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on grilling.start",
            exc_info=True,
        )
    return result


@router.post("/answer", response_model=Dict[str, Any])
async def answer_grill(req: AnswerRequest):
    """Submit answer to current question. Returns next question or finalize.

    Args:
        req: req 参数。
    """
    from core.api.core_facade import continue_grilling
    if not req.answer or not req.answer.strip():
        raise HTTPException(status_code=400, detail="Answer cannot be empty")
    result = continue_grilling(req.session_id, req.answer.strip())
    # 为什么：默认路径 — grilling answer 登记 Session（续跑面）
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(req.session_id or ""),
            source="grilling.answer",
            extra={"status": str((result or {}).get("status") or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on grilling.answer",
            exc_info=True,
        )
    return result


@router.post("/skip", response_model=Dict[str, Any])
async def skip_grill(req: AnswerRequest):
    """Skip current non-required question.

    Args:
        req: req 参数。
    """
    from core.api.core_facade import skip_grilling_question
    result = skip_grilling_question(req.session_id)
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message", "Cannot skip"))
    return result


@router.get("/progress/{session_id}", response_model=Dict[str, Any])
async def progress_grill(session_id: str):
    """Get current grilling session state for UI recovery on page refresh.

    Args:
        session_id: session 标识。
    """
    from core.api.core_facade import get_grilling_progress
    return get_grilling_progress(session_id)


class FinalizeRequest(BaseModel):
    """FinalizeRequest。"""
    session_id: str


@router.post("/finalize", response_model=Dict[str, Any])
async def finalize_grill(req: FinalizeRequest):
    """Skip remaining questions and finalize the grilling session.

    Args:
        req: req 参数。
    """
    from core.api.core_facade import _finalize_grilling
    result = _finalize_grilling(req.session_id)
    # 为什么：默认路径 — grilling finalize 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(req.session_id or ""),
            source="grilling.finalize",
            extra={"status": str((result or {}).get("status") or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on grilling.finalize",
            exc_info=True,
        )
    return result
