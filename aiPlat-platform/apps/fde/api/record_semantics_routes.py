"""FDE N17 记录级语义校验 — 薄路由，经 CoreFacade。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(tags=["fde-record-semantics"])


class ValidateRecordBody(BaseModel):
    """单条记录语义校验。"""

    kind: str = Field(..., min_length=1)
    data: Dict[str, Any] = Field(default_factory=dict)


class ValidateTransitionBody(BaseModel):
    """状态机单步转换校验。"""

    machine: str = Field(..., min_length=1)
    from_state: str = Field(..., min_length=1)
    to_state: str = Field(..., min_length=1)


class ScanBody(BaseModel):
    """FactLedger 扫描。"""

    domain_id: Optional[str] = None
    collection_id: Optional[str] = None
    limit: int = Field(100, ge=1, le=500)


class GateBody(BaseModel):
    """门槛门探针。"""

    suite: Optional[Dict[str, Any]] = None


@router.post("/record-semantics/validate")
async def validate_record_semantics_route(
    body: ValidateRecordBody = Body(...),
):
    """校验单条记录语义。

    Args:
        body: kind + data。
    """
    from core.api.core_facade import validate_record_semantics

    try:
        out = validate_record_semantics(kind=body.kind, data=body.data)
        # 为什么：默认路径 — record-semantics validate 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(body.kind or "record-semantics-validate")
            note_external_resume(
                sid,
                source="fde.record_semantics.validate",
                run_id=sid,
                extra={"kind": str(body.kind or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on fde.record_semantics.validate",
                exc_info=True,
            )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/record-semantics/transition")
async def validate_record_transition_route(
    body: ValidateTransitionBody = Body(...),
):
    """校验状态机单步转换。

    Args:
        body: machine/from/to。
    """
    from core.api.core_facade import validate_record_transition

    try:
        out = validate_record_transition(
            machine=body.machine,
            from_state=body.from_state,
            to_state=body.to_state,
        )
        # 为什么：默认路径 — record-semantics validate transition 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            rid = str(
                (out or {}).get("run_id")
                or ""
            ) if isinstance(out, dict) else ""
            sid = str(
                getattr(body, "session_id", None)
                or rid
                or f"rec-tr-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="fde.record_semantics.validate_transition",
                run_id=rid,
                extra={
                    "machine": str(body.machine or ""),
                    "from_state": str(body.from_state or ""),
                    "to_state": str(body.to_state or ""),
                },
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on fde.record_semantics.validate_transition",
                exc_info=True,
            )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/record-semantics/scan")
async def scan_record_semantics_route(
    body: ScanBody = Body(default_factory=ScanBody),
    tenant_id: str = Query(..., description="tenant id (required)"),
):
    """扫描 FactLedger 记录级语义违规。

    Args:
        body: 可选域/集合过滤。
        tenant_id: 租户。
    """
    from core.api.core_facade import scan_record_semantics_facts

    try:
        out = await scan_record_semantics_facts(
            tenant_id=tenant_id,
            domain_id=body.domain_id,
            collection_id=body.collection_id,
            limit=body.limit,
        )
        # 为什么：默认路径 — record-semantics scan 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            rid = str(
                (out or {}).get("run_id")
                or (out or {}).get("scan_id")
                or ""
            ) if isinstance(out, dict) else ""
            sid = str(
                getattr(body, "session_id", None)
                or rid
                or f"rec-scan-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="fde.record_semantics.scan",
                run_id=rid,
                extra={"tenant_id": str(tenant_id)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on fde.record_semantics.scan",
                exc_info=True,
            )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/record-semantics/suite")
async def run_record_semantics_suite_route():
    """运行记录级语义套件。"""
    from core.api.core_facade import run_record_semantics_suite

    out = await run_record_semantics_suite()
    # 为什么：默认路径 — record-semantics suite 登记 Session
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        rid = str(
            (out or {}).get("run_id")
            or (out or {}).get("suite_id")
            or ""
        ) if isinstance(out, dict) else ""
        sid = str(rid or f"rec-suite-{_uuid.uuid4().hex[:12]}")
        note_external_resume(
            sid,
            source="fde.record_semantics.suite",
            run_id=rid,
            extra={},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.record_semantics.suite",
            exc_info=True,
        )
    return out


@router.post("/record-semantics/gate")
async def evaluate_record_semantics_gate_route(
    body: GateBody = Body(default_factory=GateBody),
):
    """记录级语义门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_record_semantics_gate,
        run_record_semantics_suite,
    )

    suite = body.suite
    if suite is None:
        suite = await run_record_semantics_suite()
    return evaluate_record_semantics_gate(suite)
