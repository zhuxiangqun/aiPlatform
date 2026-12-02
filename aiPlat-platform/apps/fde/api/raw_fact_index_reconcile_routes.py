"""FDE N14 Raw↔Fact↔Index 对账 — 薄路由，经 CoreFacade。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(tags=["fde-raw-fact-index-reconcile"])


class ReconcileBody(BaseModel):
    """全链路对账。"""

    domain_id: Optional[str] = None
    collection_id: Optional[str] = None
    index_fact_ids: Optional[List[str]] = None
    extra_raw_ids: Optional[List[str]] = None
    limit: int = Field(500, ge=1, le=5000)


class GateBody(BaseModel):
    """门槛门探针。"""

    suite: Optional[Dict[str, Any]] = None


@router.post("/raw-fact-index-reconcile/run")
async def reconcile_raw_fact_index_route(
    body: ReconcileBody = Body(default_factory=ReconcileBody),
    tenant_id: str = Query(..., description="tenant id (required)"),
):
    """运行 Raw↔Fact↔Index 对账。

    Args:
        body: 对账参数。
        tenant_id: 租户。
    """
    from core.api.core_facade import reconcile_raw_fact_index_chain

    try:
        out = await reconcile_raw_fact_index_chain(
            tenant_id=tenant_id,
            domain_id=body.domain_id,
            collection_id=body.collection_id,
            index_fact_ids=body.index_fact_ids,
            extra_raw_ids=body.extra_raw_ids,
            limit=body.limit,
        )
        # 为什么：默认路径 — raw-fact-index reconcile 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            rid = str(
                (out or {}).get("run_id")
                or (out or {}).get("report_id")
                or ""
            ) if isinstance(out, dict) else ""
            sid = str(
                getattr(body, "session_id", None)
                or rid
                or f"rfi-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="fde.raw_fact_index.reconcile",
                run_id=rid,
                extra={
                    "tenant_id": str(tenant_id),
                    "domain_id": str(body.domain_id or ""),
                },
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on fde.raw_fact_index.reconcile",
                exc_info=True,
            )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/raw-fact-index-reconcile/suite")
async def run_raw_fact_index_reconcile_suite_route():
    """运行 Raw↔Fact↔Index 对账套件。"""
    from core.api.core_facade import run_raw_fact_index_reconcile_suite

    return await run_raw_fact_index_reconcile_suite()


@router.post("/raw-fact-index-reconcile/gate")
async def evaluate_raw_fact_index_reconcile_gate_route(
    body: GateBody = Body(default_factory=GateBody),
):
    """Raw↔Fact↔Index 对账门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_raw_fact_index_reconcile_gate,
        run_raw_fact_index_reconcile_suite,
    )

    suite = body.suite
    if suite is None:
        suite = await run_raw_fact_index_reconcile_suite()
    return evaluate_raw_fact_index_reconcile_gate(suite)
