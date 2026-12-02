"""Five-products first-slice API — Bundle export + Evidence MVP (Gate1 WP3/WP4)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from apps.fde.api.schemas import FdeItemResponse

router = APIRouter(tags=["fde-slice"], prefix="/slice")


class SliceBundleExportRequest(BaseModel):
    """SliceBundleExportRequest。"""
    scenario_id: str = Field(..., min_length=1)
    app_home: str = Field(..., min_length=1)
    out_dir: Optional[str] = None
    runtime_mode: str = "thin"


class SliceEvidenceIngestRequest(BaseModel):
    """SliceEvidenceIngestRequest。"""
    scenario_id: str = Field(..., min_length=1)
    run_id: str = ""
    bundle_version: str = ""
    runtime_version: str = ""
    events: List[Dict[str, Any]] = Field(default_factory=list)
    asset_versions: Dict[str, Any] = Field(default_factory=dict)
    # Caller assumption — not a live control-plane probe.
    assumed_reachable: bool = True
    aiplat_reachable: Optional[bool] = None  # legacy alias


class SliceEvidenceReportRequest(BaseModel):
    """SliceEvidenceReportRequest。"""
    scenario_id: str = Field(..., min_length=1)
    ingest_id: str = ""
    run_id: str = ""
    bundle_version: str = ""
    runtime_version: str = ""
    events: Optional[List[Dict[str, Any]]] = None
    asset_versions: Optional[Dict[str, Any]] = None
    assumed_reachable: bool = True
    aiplat_reachable: Optional[bool] = None  # legacy alias


@router.post("/bundle/export", response_model=FdeItemResponse)
async def slice_bundle_export(body: SliceBundleExportRequest):
    """slice_bundle_export。

    Args:
        body: 请求体。
    """
    from core.api.core_facade import export_slice_bundle

    result = export_slice_bundle(
        scenario_id=body.scenario_id,
        app_home=body.app_home,
        out_dir=body.out_dir,
        runtime_mode=body.runtime_mode,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result)
    # 为什么：默认路径 — slice bundle export 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.scenario_id)
        note_external_resume(
            sid,
            source="fde.slice.bundle_export",
            run_id=sid,
            extra={"runtime_mode": str(body.runtime_mode or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.slice.bundle_export",
            exc_info=True,
        )
    return FdeItemResponse(data=result)


@router.post("/evidence/ingest", response_model=FdeItemResponse)
async def slice_evidence_ingest(body: SliceEvidenceIngestRequest):
    """slice_evidence_ingest。

    Args:
        body: 请求体。
    """
    from core.api.core_facade import ingest_slice_evidence

    assumed = (
        body.aiplat_reachable
        if body.aiplat_reachable is not None
        else body.assumed_reachable
    )
    result = ingest_slice_evidence(
        scenario_id=body.scenario_id,
        run_id=body.run_id,
        bundle_version=body.bundle_version,
        runtime_version=body.runtime_version,
        events=body.events,
        asset_versions=body.asset_versions,
        assumed_reachable=assumed,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result)
    # 为什么：默认路径 — slice evidence ingest 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.scenario_id or body.run_id or "slice-ingest")
        note_external_resume(
            sid,
            source="fde.slice.evidence_ingest",
            run_id=str(body.run_id or sid),
            extra={"scenario_id": str(body.scenario_id or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.slice.evidence_ingest",
            exc_info=True,
        )
    return FdeItemResponse(data=result)


@router.post("/evidence/report", response_model=FdeItemResponse)
async def slice_evidence_report(body: SliceEvidenceReportRequest):
    """slice_evidence_report。

    Args:
        body: 请求体。
    """
    from core.api.core_facade import build_slice_diagnosis_report

    assumed = (
        body.aiplat_reachable
        if body.aiplat_reachable is not None
        else body.assumed_reachable
    )
    result = build_slice_diagnosis_report(
        scenario_id=body.scenario_id,
        ingest_id=body.ingest_id,
        run_id=body.run_id,
        bundle_version=body.bundle_version,
        runtime_version=body.runtime_version,
        events=body.events,
        asset_versions=body.asset_versions,
        assumed_reachable=assumed,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result)
    # 为什么：默认路径 — slice evidence report 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.scenario_id or body.run_id or "slice-report")
        note_external_resume(
            sid,
            source="fde.slice.evidence_report",
            run_id=str(body.run_id or sid),
            extra={"scenario_id": str(body.scenario_id or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.slice.evidence_report",
            exc_info=True,
        )
    return FdeItemResponse(data=result)


@router.get("/evidence/report/{report_id}", response_model=FdeItemResponse)
async def slice_evidence_get_report(report_id: str):
    """slice_evidence_get_report。

    Args:
        report_id: report 标识。
    """
    from core.api.core_facade import get_slice_diagnosis_report

    result = get_slice_diagnosis_report(report_id)
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result)
    return FdeItemResponse(data=result)


class SliceOfflineEvalRequest(BaseModel):
    """SliceOfflineEvalRequest。"""
    last_bundle_validated_at: str = Field(..., min_length=1)
    now: Optional[str] = None
    requested_ops: List[str] = Field(default_factory=list)
    has_revocation_channel: bool = False


class SliceEvidenceJsonlIngestRequest(BaseModel):
    """SliceEvidenceJsonlIngestRequest。"""
    path: str = Field(..., min_length=1)
    scenario_id: str = ""
    assumed_reachable: bool = True
    aiplat_reachable: Optional[bool] = None  # legacy alias


@router.post("/offline/evaluate", response_model=FdeItemResponse)
async def slice_offline_evaluate(body: SliceOfflineEvalRequest):
    """slice_offline_evaluate。

    Args:
        body: 请求体。
    """
    from core.api.core_facade import evaluate_slice_offline_policy

    result = evaluate_slice_offline_policy(
        last_bundle_validated_at=body.last_bundle_validated_at,
        now=body.now,
        requested_ops=body.requested_ops,
        has_revocation_channel=body.has_revocation_channel,
    )
    # 为什么：默认路径 — slice offline evaluate 登记 Session
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        data = result if isinstance(result, dict) else {}
        rid = str(data.get("run_id") or data.get("evaluation_id") or "")
        sid = str(
            getattr(body, "session_id", None)
            or rid
            or f"slice-off-{_uuid.uuid4().hex[:12]}"
        )
        note_external_resume(
            sid,
            source="fde.slice.offline_evaluate",
            run_id=rid,
            extra={},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.slice.offline_evaluate",
            exc_info=True,
        )
    return FdeItemResponse(data=result)


@router.post("/evidence/ingest-jsonl", response_model=FdeItemResponse)
async def slice_evidence_ingest_jsonl(body: SliceEvidenceJsonlIngestRequest):
    """MB-05: ingest Pi extension emit JSONL into evidence store.

    Args:
        body: 请求体。
    """
    from core.api.core_facade import ingest_slice_evidence_from_jsonl

    assumed = (
        body.aiplat_reachable
        if body.aiplat_reachable is not None
        else body.assumed_reachable
    )
    result = ingest_slice_evidence_from_jsonl(
        path=body.path,
        scenario_id=body.scenario_id,
        assumed_reachable=assumed,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result)
    # 为什么：默认路径 — slice evidence ingest-jsonl 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(
            body.scenario_id
            or (result or {}).get("run_id")
            or "slice-ingest-jsonl"
        )
        note_external_resume(
            sid,
            source="fde.slice.evidence_ingest_jsonl",
            run_id=sid,
            extra={"path": str(body.path or "")[:200]},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.slice.evidence_ingest_jsonl",
            exc_info=True,
        )
    return FdeItemResponse(data=result)
