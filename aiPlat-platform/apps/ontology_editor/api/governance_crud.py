"""Governance API — 治理管线 + 审批 + 映射验证 + 仪表盘 (v2.8)."""
import logging
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Query, Request

from apps.common_schemas import StatusResponse
from auth.request_identity import resolve_request_tenant
from core.utils.paths import get_aiplat_data_dir

router = APIRouter(prefix="/governance", tags=["governance"])


# ── Dashboard ──

@router.get("/dashboard")
async def governance_dashboard(request: Request):
    """Aggregated governance dashboard data.

    Args:
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import aggregate_dashboard
        data = aggregate_dashboard()
        if isinstance(data, dict):
            return {**data, "tenant_id": tenant_id}
        return {"data": data, "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dashboard/audit-log")
async def audit_log(request: Request, days: int = Query(7), domain: str = Query("")):
    """Governance audit log.

    Args:
        request: FastAPI Request；身份租户（N09 K18）。
        days: days 参数。
        domain: domain 参数。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        import sqlite3, os, time
        db = get_aiplat_data_dir("usage_metrics.db")
        if not os.path.exists(db):
            return {"events": [], "total": 0}
        cutoff = time.time() - days * 86400
        conn = sqlite3.connect(db, timeout=5.0)
        conn.row_factory = sqlite3.Row
        query = "SELECT * FROM usage_events WHERE timestamp >= ? ORDER BY timestamp DESC LIMIT 100"
        params = [cutoff]
        if domain:
            query = "SELECT * FROM usage_events WHERE timestamp >= ? AND domain_id = ? ORDER BY timestamp DESC LIMIT 100"
            params.append(domain)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return {"events": [dict(r) for r in rows], "total": len(rows), "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dashboard/mapping-coverage")
async def mapping_coverage_report(request: Request):
    """Data→semantic mapping coverage report (markdown).

    Args:
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import generate_mapping_report
        report = generate_mapping_report()
        return {"format": "markdown", "report": report, "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Governance Pipeline ──

@router.post("/run-cycle", response_model=StatusResponse)
async def run_cycle(data: Dict[str, Any], request: Request):
    """Run 6-step governance cycle for a domain.

    Args:
        data: data 参数。
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        domain_id = data.get("domain_id", "")
        if not domain_id:
            raise HTTPException(status_code=400, detail="domain_id required")
        from core.api.core_facade import run_cycle as _run
        steps = data.get("steps")
        auto_publish = data.get("auto_publish", False)
        # 为什么：N09 K19 — run_cycle 须透传身份租户至 maturity/GraphIndex
        result = await _run(
            domain_id, steps=steps, auto_publish=auto_publish, tenant_id=tenant_id
        )
        out = {
            "cycle_id": result.cycle_id, "domain_id": result.domain_id,
            "tenant_id": tenant_id,
            "overall_health": result.overall_health, "health_level": result.health_level,
            "recommendations": result.recommendations,
            "step_results": [{"step_name": s.step_name, "status": s.status,
                               "metrics": s.metrics, "warnings": s.warnings}
                              for s in result.step_results],
        }
        # 为什么：默认路径 — ontology governance cycle 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            cid = str(result.cycle_id or "")
            sid = str(
                data.get("session_id")
                or cid
                or f"ont-gov-{domain_id}-{_uuid.uuid4().hex[:8]}"
            )
            note_external_resume(
                sid,
                source="ontology.governance.run_cycle",
                run_id=cid,
                extra={"domain_id": str(domain_id), "health_level": str(result.health_level or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology.governance.run_cycle",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/run-all", response_model=StatusResponse)
async def run_all_cycles(request: Request):
    """Run governance cycle for all domains.

    Args:
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import run_all_domains
        # 为什么：N09 K19 — 全域治理循环同样按身份租户扫图
        results = await run_all_domains(tenant_id=tenant_id)
        out = {
            "cycles": [{"domain_id": r.domain_id, "health": r.overall_health,
                         "level": r.health_level} for r in results],
            "total": len(results),
            "tenant_id": tenant_id,
        }
        # 为什么：默认路径 — ontology governance run-all 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            sid = str(
                request.query_params.get("session_id")
                or f"ont-gov-all-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="ontology.governance.run_all",
                extra={"total": int(out.get("total") or 0), "tenant_id": str(tenant_id or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology.governance.run_all",
                exc_info=True,
            )
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cycle-history")
async def cycle_history(request: Request, domain_id: str = Query(""), limit: int = Query(10)):
    """Governance cycle history.

    Args:
        request: FastAPI Request；身份租户（N09 K18）。
        domain_id: domain 标识。
        limit: 返回条数上限。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import get_cycle_history
        history = get_cycle_history(domain_id, limit)
        return {"cycles": history, "total": len(history), "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Change Approval ──

@router.get("/change-requests/pending")
async def pending_requests(request: Request, domain_id: str = Query("")):
    """List pending change requests.

    Args:
        request: FastAPI Request；身份租户（N09 K18）。
        domain_id: domain 标识。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import list_pending  # P0-A2 修复: CoreFacade 已补 re-export
        pending = list_pending(domain_id)
        return {"requests": pending, "total": len(pending), "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/change-requests/{request_id}/approve", response_model=StatusResponse)
async def approve_request(request_id: str, data: Dict[str, Any], request: Request):
    """Approve a change request.

    Args:
        request_id: request 标识。
        data: data 参数。
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import approve, note_external_resume
        approved_by = data.get("approved_by", "governance_admin")
        comment = data.get("comment", "")
        out = approve(request_id, approved_by, comment)
        # 为什么：默认路径 — ontology CR approve 登记 Session
        try:
            sid = str((data or {}).get("session_id") or request_id)
            note_external_resume(
                sid,
                source="ontology.governance.cr_approve",
                run_id=str(request_id),
                extra={"approved_by": str(approved_by)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology.governance.cr_approve",
                exc_info=True,
            )
        if isinstance(out, dict):
            return {**out, "tenant_id": tenant_id}
        return {"result": out, "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/change-requests/{request_id}/reject", response_model=StatusResponse)
async def reject_request(request_id: str, data: Dict[str, Any], request: Request):
    """Reject a change request.

    Args:
        request_id: request 标识。
        data: data 参数。
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import reject, note_external_resume  # P0-A2 修复: CoreFacade 已补 re-export
        rejected_by = data.get("rejected_by", "governance_admin")
        reason = data.get("reason", "")
        out = reject(request_id, rejected_by, reason)
        # 为什么：默认路径 — ontology CR reject 登记 Session
        try:
            sid = str((data or {}).get("session_id") or request_id)
            note_external_resume(
                sid,
                source="ontology.governance.cr_reject",
                run_id=str(request_id),
                extra={"rejected_by": str(rejected_by)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology.governance.cr_reject",
                exc_info=True,
            )
        if isinstance(out, dict):
            return {**out, "tenant_id": tenant_id}
        return {"result": out, "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/change-requests/history")
async def approval_history(request: Request, domain_id: str = Query(""), limit: int = Query(50)):
    """Approval history.

    Args:
        request: FastAPI Request；身份租户（N09 K18）。
        domain_id: domain 标识。
        limit: 返回条数上限。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import get_history  # P0-A2 修复: CoreFacade 已补 re-export
        history = get_history(domain_id, limit)
        return {"history": history, "total": len(history), "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Mapping Validation ──

@router.post("/validate-mappings/{domain_id}", response_model=StatusResponse)
async def validate_mappings(domain_id: str, request: Request):
    """Validate all data source mappings for a domain.

    Args:
        domain_id: domain 标识。
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import note_external_resume, validate_all_sources

        results = validate_all_sources(domain_id)
        out = {
            "domain_id": domain_id,
            "tenant_id": tenant_id,
            "results": [{"source_id": r.source_id, "coverage_pct": r.coverage_pct,
                          "status": r.status, "issues": len(r.issues)} for r in results],
            "total": len(results),
        }
        # 为什么：默认路径 — ontology mapping validate 登记 Session
        try:
            import logging

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology.governance.validate_mappings",
                run_id=sid,
                extra={"tenant_id": str(tenant_id or ""), "total": len(results)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology.governance.validate_mappings",
                exc_info=True,
            )
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/mapping-report/{domain_id}")
async def mapping_report(domain_id: str, request: Request):
    """Mapping coverage markdown report.

    Args:
        domain_id: domain 标识。
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import generate_mapping_report
        report = generate_mapping_report([domain_id])
        return {"format": "markdown", "report": report, "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
