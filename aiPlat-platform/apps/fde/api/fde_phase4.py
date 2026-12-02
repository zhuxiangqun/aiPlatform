"""FDE Phase 4 — security preflight (4A) + evolve proposal gate (4B) APIs.

Proxies security dry-run via CoreFacade only — no direct security_* handler imports.
AI FDE half-step: approve / reject / apply / rollback + D6 metrics.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from apps.fde.api.schemas import FdeItemResponse, FdeListResponse, FdeStatusResponse

router = APIRouter(tags=["fde-phase4"])


def resolve_live_canary_ok() -> tuple[bool, Dict[str, Any]]:
    """Read skill-router rollout health for evolve ops sync.

    Fail closed: missing router or fetch errors are not healthy
    (``canary_ok=False``), so observing patches can roll back.
    """
    sources: Dict[str, Any] = {}
    try:
        from core.api.core_facade import get_skill_router

        router_ = get_skill_router()
        if router_ is None:
            sources["canary_error"] = "skill_router_unavailable"
            return False, sources
        rollout = router_.get_rollout_status()
        if rollout is None:
            sources["canary_error"] = "rollout_status_unavailable"
            return False, sources
        bad = False
        if isinstance(rollout, list):
            for s in rollout:
                if not isinstance(s, dict):
                    continue
                if s.get("needs_rollback") or s.get("rollback_recommended") or s.get("status") in {
                    "failed",
                    "error",
                    "unhealthy",
                }:
                    bad = True
                    break
        else:
            sources["canary_error"] = "rollout_status_not_list"
            return False, sources
        ok = not bad
        sources["canary"] = {"total": len(rollout), "ok": ok}
        return ok, sources
    except Exception as e:
        sources["canary_error"] = str(e)[:160]
        return False, sources


class SecurityPreflightRequest(BaseModel):
    """SecurityPreflightRequest。"""
    force: bool = False
    max_paths: int = 20
    phase_c_enabled: bool = False
    actor: str = "fde_engineer"


class EvolveProposalRequest(BaseModel):
    """EvolveProposalRequest。"""
    keys: List[str] = Field(default_factory=list)
    proposed_changes: Dict[str, Any] = Field(default_factory=dict)
    actor: str = "agent"
    domain_id: str = ""
    touches_abox: bool = False
    touches_ontology: bool = False
    summary: str = ""


class EvolveReviewRequest(BaseModel):
    """EvolveReviewRequest。"""
    actor: str = "approver"
    reason: str = ""


@router.post("/security-preflight/run", response_model=FdeItemResponse)
async def run_security_preflight(req: SecurityPreflightRequest) -> Dict[str, Any]:
    """FDE 4A = security B/C. Default Phase B; Phase C only when phase_c_enabled=true.

    Args:
        req: req 参数。
    """
    try:
        from core.api.core_facade import (
            run_security_review_dry,
            save_fde_security_preflight_run,
        )

        dry = run_security_review_dry(
            force=bool(req.force),
            max_paths=int(req.max_paths or 20),
            phase_c_enabled=bool(req.phase_c_enabled),
        )
        if not isinstance(dry, dict):
            dry = {"status": "ok", "phase": "B", "result": dry}
        record = save_fde_security_preflight_run(
            dry_run=dry,
            actor=req.actor,
            phase_c_enabled=bool(req.phase_c_enabled),
            max_paths=int(req.max_paths or 20),
        )
        out = {
            "label": "FDE 4A = security B/C",
            "run": record,
            "dry_run_phase": dry.get("phase"),
            "dry_run_status": dry.get("status"),
            "security_report": dry.get("security_report"),
            "security_critique": dry.get("security_critique"),
            "security_evidence": dry.get("security_evidence"),
        }
        # 为什么：默认路径 — FDE security preflight 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            rid = ""
            if isinstance(record, dict):
                rid = str(record.get("run_id") or record.get("id") or "")
            sid = str(
                getattr(req, "session_id", None)
                or rid
                or f"fde-sec-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="fde.security_preflight.run",
                run_id=rid,
                extra={
                    "phase": str(dry.get("phase") or ""),
                    "status": str(dry.get("status") or ""),
                },
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on fde.security_preflight.run",
                exc_info=True,
            )
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:300]) from e


@router.get("/security-preflight/latest", response_model=FdeItemResponse)
async def latest_security_preflight() -> Dict[str, Any]:
    """latest_security_preflight。
    """
    from core.api.core_facade import get_fde_security_preflight_latest

    latest = get_fde_security_preflight_latest()
    if not latest:
        return {"label": "FDE 4A = security B/C", "run": None}
    return {"label": "FDE 4A = security B/C", "run": latest}


@router.get("/security-preflight", response_model=FdeListResponse)
async def list_security_preflight(limit: int = 10) -> Dict[str, Any]:
    """列出 security_preflight。

    Args:
        limit: 返回条数上限。
    """
    from core.api.core_facade import list_fde_security_preflight_runs

    items = list_fde_security_preflight_runs(limit=min(limit, 30))
    return {"items": items, "total": len(items)}


@router.post("/evolve-proposals/evaluate", response_model=FdeItemResponse)
async def evaluate_evolve(req: EvolveProposalRequest) -> Dict[str, Any]:
    """Phase 4B: evolve_proposal gate only — does not apply mutations.

    Args:
        req: req 参数。
    """
    from core.api.core_facade import evaluate_fde_evolve_proposal, note_external_resume

    out = evaluate_fde_evolve_proposal(
        keys=req.keys,
        proposed_changes=req.proposed_changes,
        actor=req.actor,
        domain_id=req.domain_id,
        touches_abox=req.touches_abox,
        touches_ontology=req.touches_ontology,
    )
    # 为什么：默认路径 — evolve evaluate 登记 Session
    try:
        import logging

        sid = str(
            getattr(req, "session_id", None)
            or req.domain_id
            or (out or {}).get("proposal_id")
            or "evolve-evaluate"
        )
        note_external_resume(
            sid,
            source="fde.evolve.evaluate",
            run_id=sid,
            extra={"actor": str(req.actor or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.evolve.evaluate",
            exc_info=True,
        )
    return out


@router.post("/evolve-proposals", response_model=FdeStatusResponse)
async def enqueue_evolve(req: EvolveProposalRequest) -> Dict[str, Any]:
    """enqueue_evolve。

    Args:
        req: req 参数。
    """
    from core.api.core_facade import enqueue_fde_evolve_proposal

    result = enqueue_fde_evolve_proposal(
        keys=req.keys,
        proposed_changes=req.proposed_changes,
        actor=req.actor,
        domain_id=req.domain_id,
        touches_abox=req.touches_abox,
        touches_ontology=req.touches_ontology,
        summary=req.summary,
    )
    status = "ok" if result.get("queued") or result.get("status") == "auto_allow" else "rejected"
    out = {"status": status, "message": result.get("status", ""), "data": result}
    # 为什么：默认路径 — FDE evolve enqueue 登记 Session
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        rid = str(
            (result or {}).get("proposal_id")
            or (result or {}).get("id")
            or ""
        )
        sid = str(
            getattr(req, "session_id", None)
            or rid
            or f"fde-evolve-{_uuid.uuid4().hex[:12]}"
        )
        note_external_resume(
            sid,
            source="fde.evolve.enqueue",
            run_id=rid,
            extra={"status": str(status), "domain_id": str(req.domain_id or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.evolve.enqueue",
            exc_info=True,
        )
    return out


@router.get("/evolve-proposals", response_model=FdeListResponse)
async def list_evolve(limit: int = 20) -> Dict[str, Any]:
    """列出 evolve。

    Args:
        limit: 返回条数上限。
    """
    from core.api.core_facade import list_fde_evolve_proposals

    items = list_fde_evolve_proposals(limit=min(limit, 50))
    return {"items": items, "total": len(items)}


@router.get("/evolve-proposals/metrics", response_model=FdeItemResponse)
async def evolve_metrics() -> Dict[str, Any]:
    """evolve_metrics。
    """
    from core.api.core_facade import get_fde_evolve_metrics

    return get_fde_evolve_metrics()


@router.get("/evolve-proposals/applied", response_model=FdeListResponse)
async def list_evolve_applied(limit: int = 20) -> Dict[str, Any]:
    """列出 evolve_applied。

    Args:
        limit: 返回条数上限。
    """
    from core.api.core_facade import list_fde_evolve_applied

    items = list_fde_evolve_applied(limit=min(limit, 50))
    return {"items": items, "total": len(items)}


@router.get("/evolve-proposals/applied-config", response_model=FdeItemResponse)
async def evolve_applied_config() -> Dict[str, Any]:
    """evolve_applied_config。
    """
    from core.api.core_facade import get_fde_evolve_applied_config

    return {"config": get_fde_evolve_applied_config()}


@router.post("/evolve-proposals/tick-observations", response_model=FdeItemResponse)
async def tick_evolve_observations() -> Dict[str, Any]:
    """Promote observing → stable when observation window elapsed."""
    from core.api.core_facade import tick_fde_evolve_observations, note_external_resume

    out = tick_fde_evolve_observations()
    # 为什么：默认路径 — evolve tick-observations 登记 Session
    try:
        import logging
        import uuid as _uuid

        sid = str(
            (out or {}).get("session_id")
            or (out or {}).get("proposal_id")
            or f"evolve-tick-{_uuid.uuid4().hex[:12]}"
        )
        note_external_resume(
            sid,
            source="fde.evolve.tick_observations",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.evolve.tick_observations",
            exc_info=True,
        )
    return out


class EvolveOpsSyncRequest(BaseModel):
    """Gathered by platform from Quality Bus / canary — core only receives numbers."""
    actor: str = "ops_sync"
    quality_score: Optional[float] = None
    quality_baseline: Optional[float] = None
    canary_ok: Optional[bool] = None
    # When true, platform fills quality/canary from live endpoints
    use_live_sources: bool = True


@router.post("/evolve-proposals/sync-ops", response_model=FdeItemResponse)
async def sync_evolve_ops(req: EvolveOpsSyncRequest) -> Dict[str, Any]:
    """Push Quality Bus + canary into observing patches (auto-rollback on breach).

    Args:
        req: req 参数。
    """
    from core.api.core_facade import sync_fde_evolve_ops_signals

    quality_score = req.quality_score
    canary_ok = req.canary_ok
    sources: Dict[str, Any] = {}

    if req.use_live_sources:
        if quality_score is None:
            try:
                from apps.fde.api.fde_quality_summary import fde_quality_summary

                qs = await fde_quality_summary()
                if isinstance(qs, dict) and qs.get("overall_quality") is not None:
                    quality_score = float(qs["overall_quality"])
                    sources["quality"] = {"overall_quality": quality_score, "rating": qs.get("rating")}
            except Exception as e:
                sources["quality_error"] = str(e)[:160]
        if canary_ok is None:
            canary_ok, canary_src = resolve_live_canary_ok()
            sources.update(canary_src)

    result = sync_fde_evolve_ops_signals(
        quality_score=quality_score,
        quality_baseline=req.quality_baseline,
        canary_ok=canary_ok,
        actor=req.actor,
    )
    out = {**result, "sources": sources}
    # 为什么：默认路径 — evolve sync-ops 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(
            getattr(req, "session_id", None)
            or (result or {}).get("session_id")
            or "evolve-sync-ops"
        )
        note_external_resume(
            sid,
            source="fde.evolve.sync_ops",
            run_id=sid,
            extra={"actor": str(req.actor or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.evolve.sync_ops",
            exc_info=True,
        )
    return out


@router.post("/evolve-proposals/{proposal_id}/approve", response_model=FdeStatusResponse)
async def approve_evolve(proposal_id: str, req: EvolveReviewRequest) -> Dict[str, Any]:
    """approve_evolve。

    Args:
        proposal_id: proposal 标识。
        req: req 参数。
    """
    from core.api.core_facade import approve_fde_evolve_proposal

    try:
        rec = approve_fde_evolve_proposal(proposal_id, actor=req.actor)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    out = {"status": "ok", "message": "approved", "data": rec}
    # 为什么：默认路径 — FDE evolve approve 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(getattr(req, "session_id", None) or proposal_id)
        note_external_resume(
            sid,
            source="fde.evolve.approve",
            run_id=str(proposal_id),
            extra={"actor": str(req.actor or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.evolve.approve",
            exc_info=True,
        )
    return out


@router.post("/evolve-proposals/{proposal_id}/reject", response_model=FdeStatusResponse)
async def reject_evolve(proposal_id: str, req: EvolveReviewRequest) -> Dict[str, Any]:
    """reject_evolve。

    Args:
        proposal_id: proposal 标识。
        req: req 参数。
    """
    from core.api.core_facade import reject_fde_evolve_proposal

    try:
        rec = reject_fde_evolve_proposal(proposal_id, actor=req.actor, reason=req.reason)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    out = {"status": "ok", "message": "rejected", "data": rec}
    # 为什么：默认路径 — FDE evolve reject 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(getattr(req, "session_id", None) or proposal_id)
        note_external_resume(
            sid,
            source="fde.evolve.reject",
            run_id=str(proposal_id),
            extra={"actor": str(req.actor or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.evolve.reject",
            exc_info=True,
        )
    return out


@router.post("/evolve-proposals/{proposal_id}/apply", response_model=FdeStatusResponse)
async def apply_evolve(proposal_id: str, req: EvolveReviewRequest) -> Dict[str, Any]:
    """Controlled apply → observing window (whitelist config only).

    Args:
        proposal_id: proposal 标识。
        req: req 参数。
    """
    from core.api.core_facade import apply_fde_evolve_proposal

    try:
        rec = apply_fde_evolve_proposal(proposal_id, actor=req.actor)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    out = {"status": "ok", "message": "observing", "data": rec}
    # 为什么：默认路径 — FDE evolve apply 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(
            getattr(req, "session_id", None)
            or proposal_id
        )
        note_external_resume(
            sid,
            source="fde.evolve.apply",
            run_id=str(proposal_id),
            extra={"actor": str(req.actor or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.evolve.apply",
            exc_info=True,
        )
    return out


class EvolveObserveRequest(BaseModel):
    """EvolveObserveRequest。"""
    actor: str = "system"
    metric_name: str = "quality_score"
    metric_value: float = 0.0
    baseline_value: Optional[float] = None


@router.post("/evolve-proposals/{proposal_id}/observe", response_model=FdeStatusResponse)
async def observe_evolve(proposal_id: str, req: EvolveObserveRequest) -> Dict[str, Any]:
    """Record observation sample; quality_score breach may auto-rollback.

    Args:
        proposal_id: proposal 标识。
        req: req 参数。
    """
    from core.api.core_facade import record_fde_evolve_observation

    try:
        out = record_fde_evolve_observation(
            proposal_id,
            metric_name=req.metric_name,
            metric_value=req.metric_value,
            baseline_value=req.baseline_value,
            actor=req.actor,
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    msg = "rolled_back" if isinstance(out, dict) and out.get("review_status") == "rolled_back" else "observed"
    resp = {"status": "ok", "message": msg, "data": out}
    # 为什么：默认路径 — evolve observe 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(getattr(req, "session_id", None) or proposal_id)
        note_external_resume(
            sid,
            source="fde.evolve.observe",
            run_id=str(proposal_id),
            extra={"metric_name": str(req.metric_name or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.evolve.observe",
            exc_info=True,
        )
    return resp


@router.post("/evolve-proposals/{proposal_id}/rollback", response_model=FdeStatusResponse)
async def rollback_evolve(proposal_id: str, req: EvolveReviewRequest) -> Dict[str, Any]:
    """rollback_evolve。

    Args:
        proposal_id: proposal 标识。
        req: req 参数。
    """
    from core.api.core_facade import rollback_fde_evolve_proposal

    try:
        rec = rollback_fde_evolve_proposal(proposal_id, actor=req.actor)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    out = {"status": "ok", "message": "rolled_back", "data": rec}
    # 为什么：默认路径 — FDE evolve rollback 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(getattr(req, "session_id", None) or proposal_id)
        note_external_resume(
            sid,
            source="fde.evolve.rollback",
            run_id=str(proposal_id),
            extra={"actor": str(req.actor or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.evolve.rollback",
            exc_info=True,
        )
    return out


@router.get("/usage-signal", response_model=FdeItemResponse)
async def usage_signal(domain_id: str = "") -> Dict[str, Any]:
    """S1–S4 usage signals from action_audit (not customer ROI).

    Args:
        domain_id: domain 标识。
    """
    from core.api.core_facade import get_fde_usage_signal

    payload = await get_fde_usage_signal(domain_id or "")
    return {"data": payload}


@router.get("/usage-trend", response_model=FdeItemResponse)
async def usage_trend(domain_id: str = "", days: int = 30) -> Dict[str, Any]:
    """Per-day usage trend for Tab⑧.

    Args:
        domain_id: domain 标识。
        days: days 参数。
    """
    from core.api.core_facade import get_fde_usage_trend

    payload = await get_fde_usage_trend(domain_id or "", days=days)
    return {"data": payload}

@router.get("/usage-baseline", response_model=FdeItemResponse)
async def usage_baseline(domain_id: str = "") -> Dict[str, Any]:
    """usage_baseline。

    Args:
        domain_id: domain 标识。
    """
    from core.api.core_facade import get_fde_usage_baseline

    row = await get_fde_usage_baseline(domain_id or "")
    return {"data": row or {"domain_id": domain_id, "status": "unavailable"}}


class UsageBaselineCaptureRequest(BaseModel):
    """UsageBaselineCaptureRequest。"""
    domain_id: str = ""
    days: int = 30
    captured_by: str = "fde_engineer"


@router.post("/usage-baseline/capture", response_model=FdeItemResponse)
async def usage_baseline_capture(req: UsageBaselineCaptureRequest) -> Dict[str, Any]:
    """usage_baseline_capture。

    Args:
        req: req 参数。
    """
    from core.api.core_facade import capture_fde_usage_baseline

    payload = await capture_fde_usage_baseline(
        req.domain_id or "", days=req.days, captured_by=req.captured_by
    )
    # 为什么：默认路径 — usage-baseline capture 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(req.domain_id or "fde-usage-baseline")
        note_external_resume(
            sid,
            source="fde.usage_baseline.capture",
            run_id=sid,
            extra={"days": int(req.days or 30), "captured_by": str(req.captured_by or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.usage_baseline.capture",
            exc_info=True,
        )
    return {"data": payload}


@router.get("/metric-handover", response_model=FdeItemResponse)
async def metric_handover_get(domain_id: str = "") -> Dict[str, Any]:
    """metric_handover_get。

    Args:
        domain_id: domain 标识。
    """
    from core.api.core_facade import get_fde_metric_handover

    return {"data": get_fde_metric_handover(domain_id or "")}


class MetricHandoverSaveRequest(BaseModel):
    """MetricHandoverSaveRequest。"""
    domain_id: str = ""
    patch: Dict[str, Any] = {}
    actor: str = "fde_engineer"
    refresh_usage: bool = False
    quality_score: Optional[float] = None


@router.post("/metric-handover", response_model=FdeItemResponse)
async def metric_handover_save(req: MetricHandoverSaveRequest) -> Dict[str, Any]:
    """metric_handover_save。

    Args:
        req: req 参数。
    """
    from core.api.core_facade import refresh_fde_metric_handover, save_fde_metric_handover

    if req.refresh_usage:
        data = await refresh_fde_metric_handover(
            req.domain_id or "", actor=req.actor, quality_score=req.quality_score
        )
        if req.patch:
            data = save_fde_metric_handover(req.domain_id or "", req.patch, actor=req.actor)
    else:
        data = save_fde_metric_handover(req.domain_id or "", req.patch, actor=req.actor)
    # 为什么：默认路径 — metric-handover save 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(req.domain_id or "fde-metric-handover")
        note_external_resume(
            sid,
            source="fde.metric_handover.save",
            run_id=sid,
            extra={"refresh_usage": bool(req.refresh_usage), "actor": str(req.actor or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.metric_handover.save",
            exc_info=True,
        )
    return {"data": data}


@router.get("/escort-exit", response_model=FdeItemResponse)
async def escort_exit_get(domain_id: str = "") -> Dict[str, Any]:
    """escort_exit_get。

    Args:
        domain_id: domain 标识。
    """
    from core.api.core_facade import get_fde_escort_exit

    return {"data": get_fde_escort_exit(domain_id or "")}


class EscortExitSaveRequest(BaseModel):
    """EscortExitSaveRequest。"""
    domain_id: str = ""
    patch: Dict[str, Any] = {}
    actor: str = "fde_engineer"
    evaluate: bool = False
    quality_score: Optional[float] = None
    quality_ok: Optional[bool] = None
    canary_ok: Optional[bool] = None


@router.post("/escort-exit", response_model=FdeItemResponse)
async def escort_exit_save(req: EscortExitSaveRequest) -> Dict[str, Any]:
    """escort_exit_save。

    Args:
        req: req 参数。
    """
    from core.api.core_facade import evaluate_fde_escort_exit, save_fde_escort_exit

    if req.evaluate:
        data = await evaluate_fde_escort_exit(
            req.domain_id or "",
            actor=req.actor,
            quality_score=req.quality_score,
            quality_ok=req.quality_ok,
            canary_ok=req.canary_ok,
        )
        if req.patch:
            data = save_fde_escort_exit(req.domain_id or "", req.patch, actor=req.actor)
    else:
        data = save_fde_escort_exit(req.domain_id or "", req.patch, actor=req.actor)
    # 为什么：默认路径 — escort-exit save 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(req.domain_id or "fde-escort-exit")
        note_external_resume(
            sid,
            source="fde.escort_exit.save",
            run_id=sid,
            extra={"evaluate": bool(req.evaluate), "actor": str(req.actor or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.escort_exit.save",
            exc_info=True,
        )
    return {"data": data}


@router.get("/domain-peers", response_model=FdeItemResponse)
async def domain_peers(limit: int = 30) -> Dict[str, Any]:
    """Domain-level peer baselines for Tab⑧ (not ROI; unit=domain_id).

    Args:
        limit: 返回条数上限。
    """
    from core.api.core_facade import list_fde_domain_peers

    return {"data": await list_fde_domain_peers(limit=min(max(limit, 1), 50))}
