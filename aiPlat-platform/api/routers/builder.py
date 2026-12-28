"""
Builder API router — backed by platform-local builder services.
Each endpoint proxies to the local Builder service with proper type deserialization.
"""
from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import json as _json
import logging
import os
from typing import Any, Dict, List, Optional
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse
from api.schemas_response import ProjectListResponse, ProjectStateResponse, PipelineStartResponse, TeamListResponse, StatusResponse

_svc = None


def _get_svc():
    global _svc
    if _svc is None:
        from builder.builder_project_service import _get_project_service
        _svc = _get_project_service()
    return _svc

_log = logging.getLogger(__name__)
# P1-11 修复（2026-08-25）：app 服务 base URL 可配置（跨进程硬编码 localhost:8004 收敛）
_APP_BASE_URL = os.getenv("AIPLAT_APP_BASE_URL", "http://localhost:8004").rstrip("/")
from builder.builder_team_service import BuilderTeamService
from builder.builder_auth import require_builder_access, require_admin_access
from core.api.core_facade import DomainRouter
from core.schemas_builder import (
    BuilderChatRequest,
    BuilderSessionCreateRequest,
    ProjectCreateRequest,
    TeamAssembleRequest,
)

router = APIRouter(prefix="/platform/builder", tags=["builder"])

_team_svc = BuilderTeamService()


def _team_get_svc():
    return _team_svc

_deprecation_header = {"Deprecation": "true", "Sunset": "Sat, 01 Jan 2027 00:00:00 GMT",
                        "Link": '</api/v2/projects>; rel="successor-version"'}


def _legacy_response(data: dict) -> JSONResponse:
    """Wrap legacy /sessions/ response with deprecation headers."""
    return JSONResponse(content=data, headers=_deprecation_header)


# ---- Sessions (legacy, forward to projects) ----

@router.post("/sessions", response_model=StatusResponse)
async def create_builder_session(req: BuilderSessionCreateRequest, _auth: str = Depends(require_builder_access)):
    """Legacy: auto-create project from requirement and return session info.

    Args:
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    proj = await _get_svc().create_project(ProjectCreateRequest(name=req.requirement[:30] or "新项目", description=req.requirement))
    try:
        from core.api.core_facade import note_external_resume

        sid = str(proj.project_id)
        note_external_resume(
            sid,
            source="builder.sessions.create",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.sessions.create",
            exc_info=True,
        )
    return _legacy_response({"session_id": proj.project_id, "phase": "dialogue"})

@router.post("/sessions/{session_id}/chat", response_model=StatusResponse)
async def builder_chat(session_id: str, req: BuilderChatRequest, _auth: str = Depends(require_builder_access)):
    """builder_chat。

    Args:
        session_id: 会话 ID。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().chat(session_id, req.message)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(session_id)
        note_external_resume(
            sid,
            source="builder.sessions.chat",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.sessions.chat",
            exc_info=True,
        )
    return _legacy_response(out)

@router.post("/sessions/{session_id}/confirm", response_model=StatusResponse)
async def session_confirm(session_id: str, _auth: str = Depends(require_builder_access)):
    """session_confirm。

    Args:
        session_id: 会话 ID。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().confirm_prd(session_id)
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(session_id),
            source="builder.sessions.confirm",
            run_id=str(session_id),
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.sessions.confirm",
            exc_info=True,
        )
    return _legacy_response(out)

@router.post("/sessions/{session_id}/start", response_model=StatusResponse)
async def session_start(session_id: str, _auth: str = Depends(require_builder_access)):
    """session_start。

    Args:
        session_id: 会话 ID。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().start_pipeline(session_id)
    # 为什么：默认路径 — builder session start 登记 Session（resume 另有 builder.http）
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(session_id),
            source="builder.sessions.start",
            run_id=str((out or {}).get("run_id") or session_id),
            extra={"status": str((out or {}).get("status") or "")},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.sessions.start",
            exc_info=True,
        )
    return _legacy_response(out)

@router.get("/sessions/{session_id}", response_model=StatusResponse)
async def get_session(session_id: str, _auth: str = Depends(require_builder_access)):
    """获取 session。

    Args:
        session_id: 会话 ID。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return _legacy_response(await _get_svc().get_project_state(session_id))

# ---- Session HITL (legacy, forward to projects) ----

@router.post("/sessions/{session_id}/approve-architecture", response_model=StatusResponse)
async def session_approve_architecture(session_id: str, _auth: str = Depends(require_builder_access)):
    """session_approve_architecture。

    Args:
        session_id: 会话 ID。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().approve_stage(session_id)
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(session_id),
            source="builder.sessions.approve_architecture",
            run_id=str(session_id),
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.sessions.approve_architecture",
            exc_info=True,
        )
    return _legacy_response(out)

@router.post("/sessions/{session_id}/reject-architecture", response_model=StatusResponse)
async def session_reject_architecture(session_id: str, feedback: str = "", _auth: str = Depends(require_builder_access)):
    """session_reject_architecture。

    Args:
        session_id: 会话 ID。
        feedback: feedback 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().reject_stage(session_id, feedback)
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(session_id),
            source="builder.sessions.reject_architecture",
            run_id=str(session_id),
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.sessions.reject_architecture",
            exc_info=True,
        )
    return _legacy_response(out)

@router.post("/sessions/{session_id}/approve-test-plan", response_model=StatusResponse)
async def session_approve_test_plan(session_id: str, _auth: str = Depends(require_builder_access)):
    """session_approve_test_plan。

    Args:
        session_id: 会话 ID。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().approve_stage(session_id)
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(session_id),
            source="builder.sessions.approve_test_plan",
            run_id=str(session_id),
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.sessions.approve_test_plan",
            exc_info=True,
        )
    return _legacy_response(out)

@router.post("/sessions/{session_id}/reject-test-plan", response_model=StatusResponse)
async def session_reject_test_plan(session_id: str, feedback: str = "", _auth: str = Depends(require_builder_access)):
    """session_reject_test_plan。

    Args:
        session_id: 会话 ID。
        feedback: feedback 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().reject_stage(session_id, feedback)
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(session_id),
            source="builder.sessions.reject_test_plan",
            run_id=str(session_id),
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.sessions.reject_test_plan",
            exc_info=True,
        )
    return _legacy_response(out)


# ---- Projects ----

@router.get("/projects", response_model=ProjectListResponse)
async def list_projects(_auth: str = Depends(require_builder_access)):
    """列出 projects。

    Args:
        _auth: 鉴权依赖注入（通常未使用）。
    """
    projects = await _get_svc().list_projects()
    result = [p.model_dump() if hasattr(p, 'model_dump') else p for p in projects]
    return {"projects": result, "total": len(result)}

@router.post("/projects", response_model=StatusResponse)
async def create_project(req: ProjectCreateRequest, _auth: str = Depends(require_admin_access)):
    """创建 project。

    Args:
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    project = await _get_svc().create_project(req)
    out = project.model_dump() if hasattr(project, 'model_dump') else project
    try:
        from core.api.core_facade import note_external_resume

        sid = str((out or {}).get("project_id") or getattr(project, "project_id", "") or "")
        if sid:
            note_external_resume(
                sid,
                source="builder.projects.create",
                run_id=sid,
            )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.create",
            exc_info=True,
        )
    return out

@router.get("/projects/{project_id}", response_model=StatusResponse)
async def get_project(project_id: str, _auth: str = Depends(require_builder_access)):
    """获取 project。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().get_project(project_id)

@router.delete("/projects/{project_id}", response_model=StatusResponse)
async def delete_project(project_id: str, _auth: str = Depends(require_admin_access)):
    # 审计 P1-3 修复（2026-08-25）：create 需 admin 但破坏性 delete 仅 builder —— 授权反向。
    # 删除不可逆，升级为 require_admin_access 与 create 对齐。
    """删除 project。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    ok = await _get_svc().delete_project(project_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.delete",
            run_id=sid,
            extra={"ok": bool(ok)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.delete",
            exc_info=True,
        )
    return {"status": "ok" if ok else "error", "detail": "" if ok else "项目不存在"}

@router.post("/projects/batch-delete", response_model=StatusResponse)
async def batch_delete_projects(req: Dict[str, Any], _auth: str = Depends(require_admin_access)):
    """Batch delete projects. Body: { "project_ids": ["prj_xxx", ...], "pass_rate_below": 0.01 }。

    Args:
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    project_ids = req.get("project_ids")
    pass_rate_below = req.get("pass_rate_below")
    deleted = await _get_svc().batch_delete(
        project_ids=project_ids,
        pass_rate_below=pass_rate_below,
    )
    out = {"deleted": deleted}
    # 为什么：默认路径 — builder projects batch-delete 登记 Session
    try:
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        sid = str(req.get("session_id") or f"bld-batch-del-{_uuid.uuid4().hex[:10]}")
        note_external_resume(
            sid,
            source="builder.projects.batch_delete",
            run_id=sid,
            extra={
                "deleted_count": (
                    len(deleted)
                    if isinstance(deleted, list)
                    else int(deleted or 0)
                    if isinstance(deleted, (int, float))
                    else 0
                ),
            },
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.batch_delete",
            exc_info=True,
        )
    return out

@router.get("/projects/{project_id}/state", response_model=ProjectStateResponse)
async def get_project_state(project_id: str, _auth: str = Depends(require_builder_access)):
    """获取 project_state。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().get_project_state(project_id)

@router.get("/projects/{project_id}/messages", response_model=StatusResponse)
async def get_project_messages(project_id: str, _auth: str = Depends(require_builder_access)):
    """获取 project_messages。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().get_messages(project_id)

@router.post("/projects/{project_id}/chat", response_model=StatusResponse)
async def project_chat(project_id: str, req: BuilderChatRequest, _auth: str = Depends(require_builder_access)):
    """project_chat。

    Args:
        project_id: project 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().chat(project_id, req.message)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.chat",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.chat",
            exc_info=True,
        )
    return out

@router.post("/projects/{project_id}/execute/{skill_name:path}", response_model=StatusResponse)
async def project_execute_skill(project_id: str, skill_name: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """Frontend page calls this to execute a skill through the Agent (not direct).

    Args:
        project_id: project 标识。
        skill_name: skill_name 参数。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    params = body if isinstance(body, dict) else {}
    out = await _get_svc().execute_skill(project_id, skill_name, params)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.execute_skill",
            run_id=sid,
            extra={"skill_name": str(skill_name)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.execute_skill",
            exc_info=True,
        )
    return out

@router.get("/projects/{project_id}/promotion", response_model=StatusResponse)
async def project_promotion_status(project_id: str, _auth: str = Depends(require_builder_access)):
    """Phase C W5: hop metrics + run-through promotion gate snapshot.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return _get_svc().get_promotion_status(project_id)


@router.get("/security/authz-pilot", response_model=StatusResponse)
async def authz_pilot_status(_auth: str = Depends(require_builder_access)):
    """P0-3b: authz/IDOR/SSRF pilot ledger + exit evaluation.

    Args:
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from builder.artifact_authz_smoke import evaluate_pilot_exit, load_pilot_state

    state = load_pilot_state()
    result = evaluate_pilot_exit(state)
    return {
        "ok": True,
        "pilot": result,
        "started_at": state.started_at,
        "sample_count": len(state.samples),
        "owner_name": state.owner_name,
        "owner_approval": state.owner_approval,
    }


@router.post("/security/authz-pilot/approve", response_model=StatusResponse)
async def authz_pilot_approve(
    body: dict = None,
    _auth: str = Depends(require_builder_access),
):
    """P0-3b: Dual-sign exit (security_owner + product_security).

    Args:
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from builder.artifact_authz_smoke import approve_pilot_exit

    payload = body if isinstance(body, dict) else {}
    owner = str(payload.get("owner_name") or "").strip()
    if not owner:
        raise HTTPException(status_code=422, detail="owner_name_required")
    role = str(payload.get("role") or "security_owner").strip()
    result = approve_pilot_exit(
        owner_name=owner,
        note=str(payload.get("note") or ""),
        role=role,
    )
    if result.get("status") == "error":
        raise HTTPException(status_code=422, detail=result.get("error") or "approve_failed")
    try:
        from core.api.core_facade import note_external_resume

        sid = str(payload.get("session_id") or f"authz-pilot-{owner}")
        note_external_resume(
            sid,
            source="builder.security.authz_pilot_approve",
            run_id=sid,
            extra={"role": role},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.security.authz_pilot_approve",
            exc_info=True,
        )
    return {"ok": result.get("status") == "passed", "pilot": result}

@router.post("/projects/{project_id}/files/upload", response_model=StatusResponse)
async def project_file_upload(
    project_id: str,
    file: UploadFile = File(...),
    _auth: str = Depends(require_builder_access),
):
    """Upload a file for an App Factory project. Returns file reference for skill execution.

    Args:
        project_id: project 标识。
        file: file 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    import re as _re
    import time as _time

    if not file.filename:
        raise HTTPException(status_code=400, detail="file_required")

    _app_home = Path(get_aiplat_home()) / "apps" / project_id / "current"
    _upload_dir = _app_home / "uploads"
    _upload_dir.mkdir(parents=True, exist_ok=True)

    _safe_name = _re.sub(r"[^A-Za-z0-9_.\u4e00-\u9fff-]+", "_", file.filename)
    _unique = f"{int(_time.time())}_{_safe_name}"
    _dst = _upload_dir / _unique

    _data = await file.read()
    if len(_data) > 500 * 1024 * 1024:  # 500MB limit
        raise HTTPException(status_code=413, detail="file_too_large")
    _dst.write_bytes(_data)

    _file_url = f"{_APP_BASE_URL}/app/sessions/{project_id}/uploads/{_unique}"
    out = {
        "ok": True,
        "file_name": file.filename,
        "file_size": len(_data),
        "file_path": str(_dst),
        "file_url": _file_url,
        "content_type": file.content_type or "",
    }
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.files_upload",
            run_id=sid,
            extra={"file_name": str(file.filename or "")},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.files_upload",
            exc_info=True,
        )
    return out

@router.post("/projects/{project_id}/confirm", response_model=StatusResponse)
async def project_confirm(project_id: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """project_confirm。

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    result = await _get_svc().confirm_prd(
        project_id,
        prd_data=body.get("prd"),
        force_confirm=bool(body.get("force_confirm") or body.get("force")),
    )
    # Soft error dict must become HTTP 4xx so Factory/apiClient toast the gate message
    # instead of treating 200 + status=error as success and continuing to recommend-team.
    if isinstance(result, dict) and result.get("status") == "error":
        raise HTTPException(
            status_code=400,
            detail=str(result.get("detail") or "PRD 确认失败"),
        )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.confirm",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.confirm",
            exc_info=True,
        )
    return result


@router.post("/projects/{project_id}/confirm-and-build", response_model=StatusResponse)
async def project_confirm_and_build(
    project_id: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)
):
    """One-click: confirm PRD → recommend team → start pipeline (F1).

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    result = await _get_svc().confirm_and_build(
        project_id,
        prd_data=body.get("prd"),
        force_confirm=bool(body.get("force_confirm") or body.get("force")),
    )
    if isinstance(result, dict) and result.get("status") == "error":
        raise HTTPException(
            status_code=400,
            detail=str(result.get("detail") or "确认并构建失败"),
        )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.confirm_and_build",
            run_id=str((result or {}).get("run_id") or sid),
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.confirm_and_build",
            exc_info=True,
        )
    return result

@router.post("/projects/{project_id}/recommend-team", response_model=StatusResponse)
async def recommend_team(project_id: str, _auth: str = Depends(require_builder_access)):
    """AI analyzes PRD and recommends a team configuration.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().recommend_team(project_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.recommend_team",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.recommend_team",
            exc_info=True,
        )
    return out

@router.post("/projects/{project_id}/start", response_model=PipelineStartResponse)
async def project_start(project_id: str, _auth: str = Depends(require_builder_access)):
    """project_start。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().start_pipeline(project_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.start",
            run_id=str((out or {}).get("run_id") or sid),
            extra={"status": str((out or {}).get("status") or "")},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.start",
            exc_info=True,
        )
    return out

@router.post("/projects/{project_id}/approve", response_model=StatusResponse)
async def project_approve(project_id: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """project_approve。

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    feedback = str(body.get("feedback", "") or "")
    out = await _get_svc().approve_stage(project_id, feedback=feedback)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.approve",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.approve",
            exc_info=True,
        )
    return out

@router.post("/projects/{project_id}/reject", response_model=StatusResponse)
async def project_reject(project_id: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """project_reject。

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    feedback = str(body.get("feedback", "") or "")
    out = await _get_svc().reject_stage(project_id, feedback)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.reject",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.reject",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/friction-share", response_model=StatusResponse)
async def project_friction_share(
    project_id: str,
    body: Dict[str, Any] = {},
    _auth: str = Depends(require_builder_access),
):
    """F-T4: confirm T4a friction share → local learning draft (not team Git).

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    stage_id = str((body or {}).get("stage_id") or "")
    signal = str((body or {}).get("signal") or "regenerate_count")
    detail = str((body or {}).get("detail") or "")
    out = _get_svc().confirm_friction_share(
        project_id,
        stage_id=stage_id,
        signal=signal,
        detail=detail,
    )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.friction_share",
            run_id=sid,
            extra={"stage_id": stage_id, "signal": signal},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.friction_share",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/digest", response_model=StatusResponse)
async def project_team_digest(project_id: str, _auth: str = Depends(require_builder_access)):
    """F-T5: metrics-only digest slice for completion panel.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from core.api.core_facade import build_team_digest, record_digest_view

    st = await _get_svc().get_project_state(project_id)
    proj = {}
    try:
        card = _get_svc()._projects.get(project_id) or {}
        if isinstance(card, dict):
            proj = card
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
    dig = None
    if isinstance(st, dict) and isinstance(st.get("team_digest"), dict):
        dig = st["team_digest"]
    if not dig:
        dig = build_team_digest(project_id=project_id, project=proj)
    try:
        record_digest_view(project_id)
        dig = dict(dig)
        dig["view_recorded"] = True
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
    return dig


@router.get("/projects/{project_id}/structure-diagram", response_model=StatusResponse)
async def project_structure_diagram(
    project_id: str, _auth: str = Depends(require_builder_access)
):
    """Oversight: deterministic stage Mermaid (tool_result facts; no LLM).

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from core.api.core_facade import STATE_STRUCTURE_KEY, build_run_structure_diagram

    st = await _get_svc().get_project_state(project_id)
    state = st.get("state") if isinstance(st, dict) else {}
    diagram = None
    if isinstance(st, dict) and isinstance(st.get("structure_diagram"), dict):
        diagram = st["structure_diagram"]
    if not isinstance(diagram, dict) and isinstance(state, dict):
        diagram = state.get(STATE_STRUCTURE_KEY)
    if not isinstance(diagram, dict) or not diagram.get("mermaid"):
        proj = {}
        try:
            card = _get_svc()._projects.get(project_id) or {}
            if isinstance(card, dict):
                proj = card
                if isinstance(proj.get("structure_diagram"), dict):
                    diagram = proj["structure_diagram"]
        except Exception:
            logging.getLogger(__name__).debug(
                "structure_diagram project card read skipped", exc_info=True
            )
        if not isinstance(diagram, dict) or not diagram.get("mermaid"):
            stages = proj.get("team_stages") if isinstance(proj, dict) else []
            diagram = build_run_structure_diagram(
                state if isinstance(state, dict) else {},
                stages=stages or [],
            )
    return {
        "status": "ok",
        "structure_diagram": diagram if isinstance(diagram, dict) else {},
        "source_type": (diagram or {}).get("source_type", "tool_result")
        if isinstance(diagram, dict)
        else "tool_result",
    }


@router.post("/projects/{project_id}/evidence-metrics", response_model=StatusResponse)
async def project_evidence_metrics(
    project_id: str,
    body: Dict[str, Any] = {},
    _auth: str = Depends(require_builder_access),
):
    """Oversight P1: record verification metrics from sandboxed evidence UI.

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    raw = (body or {}).get("events")
    events: list = []
    if isinstance(raw, list):
        events = raw
    elif isinstance(raw, str) and raw.strip():
        events = [raw.strip()]
    elif isinstance((body or {}).get("event"), str):
        events = [str(body.get("event"))]
    out = _get_svc().record_evidence_metrics(project_id, events=events)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.evidence_metrics",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.evidence_metrics",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/evidence-page", response_model=StatusResponse)
async def project_evidence_page(
    project_id: str, _auth: str = Depends(require_builder_access)
):
    """Oversight P1: discardable evidence page (template+JSON; TTL; read-only).

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from core.api.core_facade import (
        STATE_EVIDENCE_KEY,
        build_run_evidence_page,
        is_evidence_expired,
    )

    st = await _get_svc().get_project_state(project_id)
    state = st.get("state") if isinstance(st, dict) else {}
    page = None
    if isinstance(st, dict) and isinstance(st.get("evidence_page"), dict):
        page = st["evidence_page"]
    if (not isinstance(page, dict) or not page.get("html")) and isinstance(state, dict):
        page = state.get(STATE_EVIDENCE_KEY)
    if not isinstance(page, dict) or not page.get("html"):
        proj = {}
        try:
            card = _get_svc()._projects.get(project_id) or {}
            if isinstance(card, dict):
                proj = card
        except Exception:
            logging.getLogger(__name__).debug(
                "evidence_page project card read skipped", exc_info=True
            )
        stages = proj.get("team_stages") if isinstance(proj, dict) else []
        page = build_run_evidence_page(
            state if isinstance(state, dict) else {},
            stages=stages or [],
        )
    metrics = None
    try:
        from core.api.core_facade import STATE_EVIDENCE_METRICS_KEY

        if isinstance(state, dict) and isinstance(state.get(STATE_EVIDENCE_METRICS_KEY), dict):
            metrics = state[STATE_EVIDENCE_METRICS_KEY]
        if not isinstance(metrics, dict):
            card = _get_svc()._projects.get(project_id) or {}
            if isinstance(card, dict) and isinstance(card.get("evidence_metrics"), dict):
                metrics = card["evidence_metrics"]
    except Exception:
        logging.getLogger(__name__).debug(
            "evidence_metrics read skipped", exc_info=True
        )
    if isinstance(page, dict):
        page = dict(page)
        page["expired"] = is_evidence_expired(page)
        page["can_trigger_coding"] = False
        page["can_trigger_deploy"] = False
        page["read_only"] = True
    return {
        "status": "ok",
        "evidence_page": page if isinstance(page, dict) else {},
        "evidence_metrics": metrics if isinstance(metrics, dict) else {},
        "source_type": (page or {}).get("source_type", "tool_result")
        if isinstance(page, dict)
        else "tool_result",
        "expired": bool((page or {}).get("expired")) if isinstance(page, dict) else False,
    }


# ── Team harness (T1c / T3b / T6') ──────────────────────────────────────────

@router.post("/team-harness/push", response_model=StatusResponse)
async def team_harness_push(
    body: Dict[str, Any] = {},
    _auth: str = Depends(require_admin_access),
):
    """T1c: push contribute branch + MR template (never pushes main).

    Args:
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from core.api.core_facade import push_team_harness, note_external_resume

    out = push_team_harness(
        paths=list(body.get("paths") or []) or None,
        branch=str(body.get("branch") or ""),
        message=str(body.get("message") or ""),
        base=str(body.get("base") or ""),
        dry_run=bool(body.get("dry_run")),
        include_local_learnings=bool(body.get("include_local_learnings")),
    )
    try:
        sid = str((body or {}).get("session_id") or (body or {}).get("branch") or "team_harness_push")
        note_external_resume(
            sid,
            source="builder.team_harness.push",
            run_id=sid,
            extra={"dry_run": bool((body or {}).get("dry_run"))},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.team_harness.push",
            exc_info=True,
        )
    return out


@router.post("/team-harness/sources/apply", response_model=StatusResponse)
async def team_harness_sources_apply(
    body: Dict[str, Any] = {},
    _auth: str = Depends(require_admin_access),
):
    """T3b: merge configured secondary sources under team/sources/{ns}/.

    Args:
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from core.api.core_facade import (
        apply_configured_sources,
        configure_sources,
        merge_source_tree,
        note_external_resume,
    )

    if isinstance(body.get("sources"), list) and body["sources"]:
        configure_sources(body["sources"])
    if body.get("path") and body.get("namespace"):
        from pathlib import Path

        out = merge_source_tree(
            Path(str(body["path"])).expanduser(),
            namespace=str(body["namespace"]),
        )
    else:
        out = apply_configured_sources(dry_run=bool(body.get("dry_run")))
    # 为什么：默认路径 — team harness sources apply 登记 Session
    try:
        sid = str((body or {}).get("session_id") or (body or {}).get("namespace") or "team_harness_sources")
        note_external_resume(
            sid,
            source="builder.team_harness.sources_apply",
            run_id=sid,
            extra={"dry_run": bool((body or {}).get("dry_run"))},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.team_harness.sources_apply",
            exc_info=True,
        )
    return out


@router.post("/team-harness/export-seed", response_model=StatusResponse)
async def team_harness_export_seed(
    body: Dict[str, Any] = {},
    _auth: str = Depends(require_admin_access),
):
    """T6': export TeamAI-compatible seed (never writes .cursor/.claude).

    Args:
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from core.api.core_facade import export_teamai_seed, note_external_resume

    out = export_teamai_seed(
        str(body.get("dest") or ""),
        include_learnings=bool(body.get("include_learnings")),
        include_sources=body.get("include_sources", True) is not False,
        overwrite=body.get("overwrite", True) is not False,
    )
    try:
        sid = str((body or {}).get("session_id") or (body or {}).get("dest") or "team_harness_export")
        note_external_resume(
            sid,
            source="builder.team_harness.export_seed",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.team_harness.export_seed",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/rollback/{stage_id:path}", response_model=StatusResponse)
async def project_rollback(project_id: str, stage_id: str, _auth: str = Depends(require_builder_access)):
    """project_rollback。

    Args:
        project_id: project 标识。
        stage_id: stage 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().rollback_stage(project_id, stage_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.rollback",
            run_id=sid,
            extra={"stage_id": str(stage_id)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.rollback",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/rollback-prd", response_model=StatusResponse)
async def project_rollback_prd(project_id: str, _auth: str = Depends(require_builder_access)):
    """project_rollback_prd。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().rollback_prd(project_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.rollback_prd",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.rollback_prd",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/update-prd", response_model=StatusResponse)
async def project_update_prd(project_id: str, body: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """Update PRD directly without going through PM chat again.

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    prd = body.get("prd", body)
    result = await _get_svc().update_prd(
        project_id, prd,
        force_confirm=bool(body.get("force_confirm") or body.get("force")),
    )
    if isinstance(result, dict) and result.get("status") == "error":
        raise HTTPException(
            status_code=400,
            detail=str(result.get("detail") or "PRD 更新失败"),
        )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.update_prd",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.update_prd",
            exc_info=True,
        )
    return result


@router.post("/projects/{project_id}/import-repo", response_model=StatusResponse)
async def project_import_repo(
    project_id: str,
    request: Request,
    file: Optional[UploadFile] = File(default=None),
    existing_path: str = Form(default=""),
    _auth: str = Depends(require_builder_access),
):
    """L2: import existing code (zip upload or AIPLAT_HOME path) → manifest → state.

    Args:
        project_id: project 标识。
        request: FastAPI Request。
        file: file 参数。
        existing_path: existing_path 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    if file is not None:
        zip_bytes = await file.read()
        if not zip_bytes:
            raise HTTPException(400, detail="上传的 zip 为空")
        out = await _get_svc().import_repo(project_id, zip_bytes=zip_bytes)
    elif existing_path:
        out = await _get_svc().import_repo(project_id, existing_path=existing_path)
    else:
        raise HTTPException(400, detail="需要 zip 文件上传或 existing_path 二选一")
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.import_repo",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.import_repo",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/imported-files", response_model=StatusResponse)
async def project_imported_files(project_id: str, _auth: str = Depends(require_builder_access)):
    """L2: imported manifest for frontend file selection (勾选 + 修改意图).

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().list_imported_files(project_id)


@router.get("/import-stats", response_model=StatusResponse)
async def import_stats(_auth: str = Depends(require_builder_access)):
    """L2 telemetry: skip_pytest_gate ratio — >40% triggers L3 priority alert.

    Args:
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().get_import_stats()


# ---- L3: incremental merge (plan-app-factory-l3) ----

@router.post("/projects/{project_id}/merge-preview", response_model=StatusResponse)
async def project_merge_preview(project_id: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """L3: build per-file merge previews (pipeline output vs imported originals).

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    module_id = str(body.get("module_id") or DomainRouter.default_module_id())
    out = await _get_svc().merge_preview(project_id, module_id=module_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.merge_preview",
            run_id=sid,
            extra={"module_id": module_id},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.merge_preview",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/merge-previews", response_model=StatusResponse)
async def project_merge_previews(project_id: str, _auth: str = Depends(require_builder_access)):
    """L3: stored merge previews + impact analysis.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().list_merge_previews(project_id)


@router.post("/projects/{project_id}/merge-apply", response_model=StatusResponse)
async def project_merge_apply(project_id: str, body: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """L3: apply approved merge previews (human review gate).

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    decisions = body.get("decisions") or {}
    out = await _get_svc().merge_apply(project_id, decisions)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.merge_apply",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.merge_apply",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/analyze-impact", response_model=StatusResponse)
async def project_analyze_impact(project_id: str, body: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """L3-P1-05: impact analysis on demand (auto-added files with reasons).

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    modify_files = body.get("modify_files") or []
    out = await _get_svc().analyze_impact_for(project_id, modify_files)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.analyze_impact",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.analyze_impact",
            exc_info=True,
        )
    return out


# ---- L4: multi-module (plan-app-factory-l4) ----

@router.post("/projects/{project_id}/modules", response_model=StatusResponse)
async def project_create_modules(project_id: str, body: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """L4: declare project modules (modules.json semantics).

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    modules = body.get("modules") or []
    out = await _get_svc().create_modules(project_id, modules)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.modules_create",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.modules_create",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/modules", response_model=StatusResponse)
async def project_list_modules(project_id: str, _auth: str = Depends(require_builder_access)):
    """L4: module list (declared + implicit default).

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().list_modules(project_id)


@router.post("/projects/{project_id}/modules/{module_id:path}/import-repo", response_model=StatusResponse)
async def project_module_import_repo(
    project_id: str, module_id: str,
    file: Optional[UploadFile] = File(default=None),
    existing_path: str = Form(default=""),
    _auth: str = Depends(require_builder_access),
):
    """L4: import code into a named module (L2 import-repo reuse).

    Args:
        project_id: project 标识。
        module_id: module 标识。
        file: file 参数。
        existing_path: existing_path 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    if file is not None:
        zip_bytes = await file.read()
        if not zip_bytes:
            raise HTTPException(400, detail="上传的 zip 为空")
        out = await _get_svc().import_repo(project_id, zip_bytes=zip_bytes, module_id=module_id)
    elif existing_path:
        out = await _get_svc().import_repo(project_id, existing_path=existing_path, module_id=module_id)
    else:
        raise HTTPException(400, detail="需要 zip 文件上传或 existing_path 二选一")
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.module_import_repo",
            run_id=sid,
            extra={"module_id": str(module_id)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.module_import_repo",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/cross-module-impact", response_model=StatusResponse)
async def project_cross_module_impact(project_id: str, body: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """L4 §3.3: cross-module impact analysis for a changed module.

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    module_id = str(body.get("module_id") or DomainRouter.default_module_id())
    out = await _get_svc().cross_module_impact(project_id, module_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.cross_module_impact",
            run_id=sid,
            extra={"module_id": module_id},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.cross_module_impact",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/module-orchestrate", response_model=StatusResponse)
async def project_module_orchestrate(project_id: str, body: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """L4 §3.4: orchestrate pipelines for changed modules in dependency order.

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    module_ids = body.get("module_ids") or []
    out = await _get_svc().module_orchestrate(project_id, module_ids)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.module_orchestrate",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.module_orchestrate",
            exc_info=True,
        )
    return out


# ---- L4.5: DB schema migration (plan-app-factory-l45) ----

@router.post("/projects/{project_id}/migration-preview", response_model=StatusResponse)
async def project_migration_preview(project_id: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """L4.5: schema diff (imported vs post-merge) → migration up/down preview.

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    module_id = str(body.get("module_id") or DomainRouter.default_module_id())
    out = await _get_svc().migration_preview(project_id, module_id=module_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.migration_preview",
            run_id=sid,
            extra={"module_id": module_id},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.migration_preview",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/migrations", response_model=StatusResponse)
async def project_list_migrations(project_id: str, _auth: str = Depends(require_builder_access)):
    """L4.5: migration history + pending.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().list_migrations(project_id)


@router.post("/projects/{project_id}/migrations/apply", response_model=StatusResponse)
async def project_apply_migrations(project_id: str, body: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """L4.5: apply pending migrations (destructive requires confirmed=true).

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    migration_ids = body.get("migration_ids") or []
    confirmed = bool(body.get("confirmed", False))
    out = await _get_svc().apply_migration(project_id, migration_ids, confirmed=confirmed)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.migrations_apply",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.migrations_apply",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/migrations/{migration_id}/rollback", response_model=StatusResponse)
async def project_rollback_migration(project_id: str, migration_id: str, _auth: str = Depends(require_builder_access)):
    """L4.5: apply down script + mark rolled_back.

    Args:
        project_id: project 标识。
        migration_id: migration 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().rollback_migration(project_id, migration_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.migration_rollback",
            run_id=sid,
            extra={"migration_id": str(migration_id)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.migration_rollback",
            exc_info=True,
        )
    return out


# ---- L5: module-level release (plan-app-factory-l5) ----

@router.post("/projects/{project_id}/release", response_model=StatusResponse)
async def project_create_release(project_id: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """L5: create versioned release from merge post-code (building → ready).

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    module_id = str(body.get("module_id") or DomainRouter.default_module_id())
    out = await _get_svc().create_release(project_id, module_id=module_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.release",
            run_id=sid,
            extra={"module_id": module_id},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.release",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/releases", response_model=StatusResponse)
async def project_list_releases(project_id: str, _auth: str = Depends(require_builder_access)):
    """L5: release history + current pointer.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().list_releases(project_id)


@router.post("/projects/{project_id}/releases/{version}/canary", response_model=StatusResponse)
async def project_release_canary(project_id: str, version: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """L5: ready → canary (golden-ratio validation marker; canary_weight sets routing %).

    Args:
        project_id: project 标识。
        version: version 参数。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    weight = int(body.get("canary_weight") or 0)
    out = await _get_svc().set_release_status(project_id, version, "canary", canary_weight=weight)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.release_canary",
            run_id=sid,
            extra={"version": str(version)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.release_canary",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/releases/{version}/full", response_model=StatusResponse)
async def project_release_full(project_id: str, version: str, _auth: str = Depends(require_builder_access)):
    """L5: canary → full (promote, current pointer switches).

    Args:
        project_id: project 标识。
        version: version 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().set_release_status(project_id, version, "full")
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.release_full",
            run_id=sid,
            extra={"version": str(version)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.release_full",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/releases/{version}/rollback", response_model=StatusResponse)
async def project_release_rollback(project_id: str, version: str, body: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """L5: roll back — current pointer switches to target_version (or latest active).

    Args:
        project_id: project 标识。
        version: version 参数。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    target_version = str(body.get("target_version") or "")
    out = await _get_svc().set_release_status(
        project_id, version, "rolled_back", target_version=target_version
    )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.release_rollback",
            run_id=sid,
            extra={"version": str(version), "target_version": target_version},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.release_rollback",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/rebuild", response_model=StatusResponse)
async def project_rebuild(
    project_id: str,
    force_regenerate: bool = False,
    _auth: str = Depends(require_builder_access),
):
    """Re-run pipeline with existing PRD data (e.g., after editing PRD).

    Args:
        project_id: project 标识。
        force_regenerate: True 时清绿锁并全量 LLM 重建。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().rebuild_project(
        project_id, force_regenerate=bool(force_regenerate)
    )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.rebuild",
            run_id=str((out or {}).get("run_id") or sid),
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.rebuild",
            exc_info=True,
        )
    return out

@router.post("/projects/{project_id}/fix", response_model=StatusResponse)
async def project_fix(project_id: str, _auth: str = Depends(require_builder_access)):
    """project_fix。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().start_fix(project_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.fix",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.fix",
            exc_info=True,
        )
    return out

@router.post("/projects/{project_id}/resume/{stage_id:path}", response_model=StatusResponse)
async def project_resume(project_id: str, stage_id: str, _auth: str = Depends(require_builder_access)):
    """Resume pipeline from a specific stage (rollback without clearing artifacts).

    Args:
        project_id: project 标识。
        stage_id: stage 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().resume_from_stage(project_id, stage_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.resume",
            run_id=sid,
            extra={"stage_id": str(stage_id)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.resume",
            exc_info=True,
        )
    return out

@router.get("/projects/{project_id}/deploy", response_model=StatusResponse)
async def project_deploy(project_id: str, _auth: str = Depends(require_builder_access)):
    """project_deploy。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    deploy_dir = await _get_svc().get_deploy_dir(project_id)
    if not deploy_dir:
        raise HTTPException(404, detail="Deploy package not ready. Run pipeline first.")
    return {"project_id": project_id, "deploy_dir": deploy_dir}


# ---- Teams ----

@router.post("/teams", response_model=StatusResponse)
async def create_team(req: TeamAssembleRequest, _auth: str = Depends(require_builder_access)):
    """创建 team。

    Args:
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _team_get_svc().create_team(req)
    try:
        from core.api.core_facade import note_external_resume

        raw = out.model_dump() if hasattr(out, "model_dump") else (out or {})
        sid = str((raw or {}).get("team_id") or (raw or {}).get("id") or "")
        if sid:
            note_external_resume(
                sid,
                source="builder.teams.create",
                run_id=sid,
            )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.teams.create",
            exc_info=True,
        )
    return out


@router.post("/teams/create-dialog", response_model=StatusResponse)
async def team_create_dialog(body: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """Conversational team assembly: clarify → stage draft. Apply to canvas then POST /teams to save.

    Args:
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    text = str(body.get("text") or "").strip()
    history = body.get("history") if isinstance(body.get("history"), list) else []
    agents = body.get("agents") if isinstance(body.get("agents"), list) else []
    try:
        from core.apps.builder.service.team_create_dialog import run_team_create_dialog_turn

        out = await run_team_create_dialog_turn(text=text, history=history, agents=agents)
        try:
            from core.api.core_facade import note_external_resume
            import uuid as _uuid

            sid = str(
                (out or {}).get("session_id")
                or (out or {}).get("draft_id")
                or f"team-dialog-{_uuid.uuid4().hex[:8]}"
            )
            note_external_resume(
                sid,
                source="builder.teams.create_dialog",
                run_id=sid,
            )
        except Exception:
            _log.debug(
                "note_external_resume failed on builder.teams.create_dialog",
                exc_info=True,
            )
        return out
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.get("/teams", response_model=TeamListResponse)
async def list_teams(_auth: str = Depends(require_builder_access)):
    """列出 teams。

    Args:
        _auth: 鉴权依赖注入（通常未使用）。
    """
    teams = await _team_get_svc().list_teams()
    return {"teams": [t.model_dump() if hasattr(t, 'model_dump') else t for t in teams], "total": len(teams)}


@router.post("/teams/dedupe", response_model=StatusResponse)
async def dedupe_teams(_auth: str = Depends(require_builder_access)):
    """Remove duplicate teams that share the same name + agent stage list.

    Args:
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = _team_get_svc().dedupe_teams()
    try:
        from core.api.core_facade import note_external_resume
        import uuid as _uuid

        sid = f"teams-dedupe-{_uuid.uuid4().hex[:8]}"
        note_external_resume(
            sid,
            source="builder.teams.dedupe",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.teams.dedupe",
            exc_info=True,
        )
    return out


@router.get("/teams/{team_id}", response_model=StatusResponse)
async def get_team(team_id: str, _auth: str = Depends(require_builder_access)):
    """获取 team。

    Args:
        team_id: team 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _team_get_svc().get_team(team_id)

@router.put("/teams/{team_id}", response_model=StatusResponse)
async def update_team(team_id: str, req: TeamAssembleRequest, _auth: str = Depends(require_builder_access)):
    """更新 team。

    Args:
        team_id: team 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    result = await _team_get_svc().update_team(team_id, req)
    if not result:
        raise HTTPException(404, detail="Team not found")
    try:
        from core.api.core_facade import note_external_resume

        sid = str(team_id)
        note_external_resume(
            sid,
            source="builder.teams.update",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.teams.update",
            exc_info=True,
        )
    return result

@router.delete("/teams/{team_id}", response_model=StatusResponse)
async def delete_team(team_id: str, _auth: str = Depends(require_admin_access)):
    """删除 team。

    Args:
        team_id: team 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    ok = await _team_get_svc().delete_team(team_id)
    if not ok:
        raise HTTPException(404, detail="Team not found")
    try:
        from core.api.core_facade import note_external_resume

        sid = str(team_id)
        note_external_resume(
            sid,
            source="builder.teams.delete",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.teams.delete",
            exc_info=True,
        )
    return {"status": "ok", "ok": True, "detail": "", "id": team_id}

@router.post("/teams/{team_id}/run", response_model=StatusResponse)
async def run_team(team_id: str, body: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """run_team。

    Args:
        team_id: team 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _team_get_svc().run_team(team_id, body.get("description", ""))
    try:
        from core.api.core_facade import note_external_resume

        sid = str(
            (body or {}).get("session_id")
            or (out or {}).get("run_id")
            or (out or {}).get("project_id")
            or team_id
        )
        note_external_resume(
            sid,
            source="builder.teams.run",
            run_id=str((out or {}).get("run_id") or sid),
            extra={"team_id": str(team_id)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.teams.run",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/graph", response_model=StatusResponse)
async def get_pipeline_graph(project_id: str, _auth: str = Depends(require_builder_access)):
    """Return pipeline execution graph data for visualization.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().get_graph(project_id)


@router.post("/projects/{project_id}/test", response_model=StatusResponse)
async def run_project_tests(project_id: str, _auth: str = Depends(require_builder_access)):
    """Run E2E smoke + repo tests for a completed project pipeline.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().run_tests(project_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.test",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.test",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/last-test-report", response_model=StatusResponse)
async def get_last_test_report(project_id: str, _auth: str = Depends(require_builder_access)):
    """最近一次真实测试报告（含 bug_summary/suggested_fix）。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    report = await _get_svc().get_last_test_report(project_id)
    if report is None:
        return {"status": "empty", "detail": "no_test_report"}
    if isinstance(report, dict) and not report.get("status"):
        out = dict(report)
        out["status"] = "ok"
        return out
    return report


@router.post("/projects/{project_id}/regenerate", response_model=StatusResponse)
async def regenerate_project_stage(project_id: str, req: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """Regenerate a specific stage with human feedback, then resume pipeline.

    Args:
        project_id: project 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    stage_id = str(req.get("stage_id") or "")
    feedback = str(req.get("feedback") or "")
    if not stage_id or not feedback:
        raise HTTPException(400, detail="stage_id and feedback are required")
    preserve = req.get("preserve_artifacts")
    if not isinstance(preserve, list):
        preserve = None
    # Re-running test_executor must not rewrite the frozen exam suite
    sid = stage_id.strip().lower()
    if preserve is None and sid in (
        "test_executor",
        "test_report",
        "agent_true_test",
        "canvas_node_6",
    ):
        preserve = ["test_cases", "test_questions"]
    out = await _get_svc().regenerate_stage(
        project_id, stage_id, feedback, preserve_artifacts=preserve
    )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.regenerate",
            run_id=sid,
            extra={"stage_id": stage_id},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.regenerate",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/fix-from-report", response_model=StatusResponse)
async def project_fix_from_report(project_id: str, req: Dict[str, Any] = {}, _auth: str = Depends(require_builder_access)):
    """Deterministic one-click fix from test_report (no ReAct orchestrator agent).

    Args:
        project_id: project 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    test_report = str((req or {}).get("test_report") or "")
    regen_tc = bool((req or {}).get("regenerate_test_cases") or False)
    dry_run = bool((req or {}).get("dry_run") or False)
    force = bool((req or {}).get("force") or False)
    out = await _get_svc().fix_from_test_report(
        project_id,
        test_report,
        regenerate_test_cases=regen_tc,
        dry_run=dry_run,
        force=force,
    )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.fix_from_report",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.fix_from_report",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/locate-max-error", response_model=StatusResponse)
async def locate_project_max_error(project_id: str, req: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """Locate the max error-contribution node from the decision trace graph.

    Args:
        project_id: project 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    failed_stage_ids = req.get("failed_stage_ids") or []
    out = await _get_svc().locate_max_error_node(project_id, failed_stage_ids)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.locate_max_error",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.locate_max_error",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/generate-hypotheses", response_model=StatusResponse)
async def generate_project_hypotheses(project_id: str, req: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """Generate root-cause hypotheses from the decision trace graph.

    Args:
        project_id: project 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    failed_stage_ids = req.get("failed_stage_ids") or []
    test_report = str(req.get("test_report") or "")
    out = await _get_svc().generate_fix_hypotheses(project_id, failed_stage_ids, test_report)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.generate_hypotheses",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.generate_hypotheses",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/run-report", response_model=StatusResponse)
async def build_project_run_report(project_id: str, req: Dict[str, Any], _auth: str = Depends(require_builder_access)):
    """Build a governance/explainability report for a pipeline run.

    Args:
        project_id: project 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    failed_stage_ids = req.get("failed_stage_ids") or []
    test_report = str(req.get("test_report") or "")
    cost_used_usd = float(req.get("cost_used_usd") or 0.0)
    cost_budget_usd = float(req.get("cost_budget_usd") or 0.0)
    out = await _get_svc().build_run_report(
        project_id, failed_stage_ids, test_report, cost_used_usd, cost_budget_usd
    )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.run_report",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.run_report",
            exc_info=True,
        )
    return out


@router.put("/projects/{project_id}/stages/{stage_id}/artifact", response_model=StatusResponse)
async def update_stage_artifact(project_id: str, stage_id: str, req: Dict[str, Any],
                                 _auth: str = Depends(require_builder_access)):
    """Manually edit a stage's output artifact — user edits content, then can rebuild from this stage.

    Args:
        project_id: project 标识。
        stage_id: stage 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    content = str(req.get("content") or req.get("raw_output") or "")
    if not content.strip():
        raise HTTPException(400, detail="content is required")
    try:
        result = await _get_svc().update_stage_artifact(project_id, stage_id, content)
    except ValueError as e:
        msg = str(e)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(code, detail=msg) from e
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.update_artifact",
            run_id=sid,
            extra={"stage_id": str(stage_id)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.update_artifact",
            exc_info=True,
        )
    return {
        "status": result.get("status") or "updated",
        "message": f"artifact {result.get('artifact_key') or stage_id} updated",
        "detail": result.get("artifact_key") or stage_id,
    }


@router.post("/projects/{project_id}/export-pi-bundle", response_model=StatusResponse)
async def export_project_pi_bundle(project_id: str, _auth: str = Depends(require_builder_access)):
    """Export deployed Agent app (~/.aiplat/apps/{id}/current) as a Pi Package.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    result = await _get_svc().export_pi_bundle(project_id)
    if not result.get("ok") and not result.get("skipped"):
        raise HTTPException(status_code=400, detail=result.get("error") or "export failed")
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.export_pi_bundle",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.export_pi_bundle",
            exc_info=True,
        )
    return result


@router.get("/projects/{project_id}/export-pi-bundle.zip")
async def download_project_pi_bundle_zip(
    project_id: str, _auth: str = Depends(require_builder_access)
):
    """Download Pi Package as a zip for user-side delivery (pi -e / thin HTTP).

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from builder.pi_bundle_export import zip_pi_bundle_for_project

    zip_path, meta = zip_pi_bundle_for_project(project_id)
    if meta.get("skipped"):
        raise HTTPException(
            status_code=400,
            detail=meta.get("error") or "no agent_manifest — Code mode apps have no Pi export",
        )
    if not zip_path or not zip_path.is_file():
        raise HTTPException(status_code=400, detail=meta.get("error") or "zip failed")
    return FileResponse(
        path=str(zip_path),
        media_type="application/zip",
        filename=str(meta.get("download_name") or f"aiplat-pi-{project_id}.zip"),
    )


@router.post("/workspace-agents/{agent_id}/export-pi-bundle", response_model=StatusResponse)
async def export_workspace_agent_pi_bundle(
    agent_id: str, _auth: str = Depends(require_builder_access)
):
    """Stage workspace Agent (~/.aiplat/agents/{id}) and export as Pi Package.

    Args:
        agent_id: 工作区 Agent id。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from builder.pi_bundle_export import export_pi_bundle_for_agent

    result = export_pi_bundle_for_agent(agent_id)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error") or "export failed")
    return result


@router.get("/workspace-agents/{agent_id}/export-pi-bundle.zip")
async def download_workspace_agent_pi_bundle_zip(
    agent_id: str, _auth: str = Depends(require_builder_access)
):
    """Download workspace Agent Pi Package zip (factory-out delivery).

    Args:
        agent_id: 工作区 Agent id。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from builder.pi_bundle_export import zip_pi_bundle_for_agent

    zip_path, meta = zip_pi_bundle_for_agent(agent_id)
    if not zip_path or not zip_path.is_file():
        raise HTTPException(status_code=400, detail=meta.get("error") or "zip failed")
    return FileResponse(
        path=str(zip_path),
        media_type="application/zip",
        filename=str(meta.get("download_name") or f"aiplat-pi-agent-{agent_id}.zip"),
    )


@router.get("/projects/{project_id}/promotable-assets", response_model=StatusResponse)
async def list_promotable_assets(project_id: str, _auth: str = Depends(require_builder_access)):
    """列出工厂 app 可晋升到工作区的资产（P4 UI 勾选）。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖。
    """
    from core.api.core_facade import list_promotable_factory_assets

    return list_promotable_factory_assets(project_id)


@router.get("/projects/{project_id}/asset-inventory", response_model=StatusResponse)
async def get_project_asset_inventory(project_id: str, _auth: str = Depends(require_builder_access)):
    """只读：本项目应用的 Agent/Skill/Tool/MCP/Team（Workflow）清单。

    合并 ``apps/{app}`` 落盘与架构 ``capability_bom``（标注新建/复用）。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖。
    """
    from core.api.core_facade import list_factory_app_asset_inventory

    proj = _get_svc()._projects.get(project_id) or {}
    app_name = str(proj.get("app_name") or project_id).strip() or project_id
    architecture = None
    try:
        arch_path = Path(get_aiplat_home()) / "output" / project_id / "architecture.json"
        if arch_path.is_file():
            raw = arch_path.read_text(encoding="utf-8")
            if raw.lstrip().startswith("{"):
                architecture = _json.loads(raw)
            else:
                architecture = {"raw_output": raw}
    except Exception:
        _log.debug("asset-inventory architecture load skipped", exc_info=True)
    out = list_factory_app_asset_inventory(app_name, architecture=architecture)
    out["project_id"] = project_id
    return out


@router.post("/projects/{project_id}/asset-inventory/backfill-bom", response_model=StatusResponse)
async def backfill_project_capability_bom(
    project_id: str,
    body: dict | None = None,
    _auth: str = Depends(require_builder_access),
):
    """一键把「仅落盘」资产补进 architecture.capability_bom 并写回磁盘。

    Body: ``{items?: [{kind,name}]}``；缺省补全部 disk_only。

    Args:
        project_id: project 标识。
        body: 可选指定补开项。
        _auth: 鉴权依赖。
    """
    import json as _json

    from core.api.core_facade import (
        backfill_factory_capability_bom,
        list_factory_app_asset_inventory,
    )

    payload = body if isinstance(body, dict) else {}
    proj = _get_svc()._projects.get(project_id) or {}
    app_name = str(
        payload.get("app_name") or proj.get("app_name") or project_id
    ).strip() or project_id
    arch_path = Path(get_aiplat_home()) / "output" / project_id / "architecture.json"
    architecture: Any = None
    raw_text = ""
    try:
        if arch_path.is_file():
            raw_text = arch_path.read_text(encoding="utf-8")
            if raw_text.lstrip().startswith("{"):
                architecture = _json.loads(raw_text)
            else:
                architecture = {"raw_output": raw_text}
    except Exception:
        _log.debug("backfill-bom architecture load skipped", exc_info=True)
        return {
            "ok": False,
            "error": "architecture_load_failed",
            "project_id": project_id,
            "added": [],
        }

    inv = list_factory_app_asset_inventory(app_name, architecture=architecture)
    items = payload.get("items") if isinstance(payload.get("items"), list) else None
    if not items:
        items = list(inv.get("disk_only") or [])
    if not items:
        return {
            "ok": True,
            "project_id": project_id,
            "added": [],
            "message": "no_disk_only",
            "inventory": inv,
        }

    result = backfill_factory_capability_bom(architecture, items)
    if not result.get("ok"):
        result["project_id"] = project_id
        return result
    arch_out = result.get("architecture")
    try:
        arch_path.parent.mkdir(parents=True, exist_ok=True)
        text = _json.dumps(arch_out, ensure_ascii=False, indent=2)
        arch_path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
        result["wrote"] = str(arch_path)
    except Exception as e:
        _log.warning("backfill-bom write failed: %s", e)
        return {
            "ok": False,
            "error": "architecture_write_failed",
            "detail": str(e)[:200],
            "project_id": project_id,
            "added": result.get("added") or [],
        }
    inv2 = list_factory_app_asset_inventory(app_name, architecture=arch_out)
    result["project_id"] = project_id
    result["inventory"] = inv2
    return result


@router.post("/projects/{project_id}/promote-to-workspace", response_model=StatusResponse)
async def promote_project_to_workspace(
    project_id: str,
    body: dict | None = None,
    _auth: str = Depends(require_builder_access),
):
    """一键晋升工厂资产到工作区库（P4；默认 lifecycle=draft）。

    Body: ``{items?, submit_for_review?, on_conflict?, app_name?}``。

    Args:
        project_id: project 标识。
        body: 可选勾选项与冲突策略。
        _auth: 鉴权依赖。
    """
    from core.api.core_facade import promote_factory_assets_to_workspace

    payload = body if isinstance(body, dict) else {}
    app_name = str(payload.get("app_name") or project_id).strip() or project_id
    items = payload.get("items") if isinstance(payload.get("items"), list) else None
    return promote_factory_assets_to_workspace(
        project_id,
        app_name,
        items,
        submit_for_review=bool(payload.get("submit_for_review")),
        on_conflict=str(payload.get("on_conflict") or "skip"),
    )


@router.post("/projects/{project_id}/deploy-to-app", response_model=StatusResponse)
async def deploy_project_to_app(project_id: str, _auth: str = Depends(require_builder_access)):
    """Deploy pipeline output to aiPlat-app (port 8004).

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    # Verify project signature before deploy
    try:
        proj = _get_svc()._projects.get(project_id)
        if proj and proj.get("metadata", {}).get("provenance", {}).get("signature"):
            import os, json as _json, hashlib as _hashlib
            from core.api.core_facade import verify_skill_signature  # v2.5: canonical path
            proj_dir = os.path.join(get_aiplat_home(), "projects", project_id)
            manifest_path = os.path.join(proj_dir, "PROJECT.manifest.json")
            proj_json = os.path.join(proj_dir, "project.json")
            if os.path.exists(manifest_path) and os.path.exists(proj_json):
                with open(manifest_path) as f: manifest = _json.load(f)
                h = _hashlib.sha256(); h.update(Path(proj_json).read_bytes())
                sig = manifest.get("signature")
                if sig:
                    r = verify_skill_signature(skill_id=project_id, version=manifest.get("version", "0.1.0"),
                        bundle_sha256=h.hexdigest(), signature=sig, trusted_keys={})
                    if not r.get("verified"):
                        raise HTTPException(status_code=403, detail=f"Project signature verification failed before deploy")
    except HTTPException: raise
    except Exception:
        _log.warning("拒绝部署（fail-closed）: 签名验证异常 project_id=%s", project_id, exc_info=True)
        raise HTTPException(status_code=403, detail="Project signature verification failed before deploy")
    out = await _get_svc().deploy_to_app(project_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.deploy_to_app",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.deploy_to_app",
            exc_info=True,
        )
    return out


# ---- Generated-app runtime (2026-08-27, artifact-side wiring: daemon_jobs 生成物适用 已接线) ----
@router.post("/projects/{project_id}/runtime/launch", response_model=StatusResponse)
async def launch_generated_app(project_id: str, _auth: str = Depends(require_builder_access)):
    """检测生成 app 入口并经 daemon_jobs 托管启动（生成 app 运行能力，自动测试前置）。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().runtime_launch(project_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.runtime_launch",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.runtime_launch",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/runtime", response_model=StatusResponse)
async def get_generated_app_runtime(project_id: str, _auth: str = Depends(require_builder_access)):
    """生成 app 运行状态（daemon job 存活 + 端口 + 入口类型）。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().runtime_status(project_id)


@router.post("/projects/{project_id}/runtime/stop", response_model=StatusResponse)
async def stop_generated_app(project_id: str, _auth: str = Depends(require_builder_access)):
    """停止生成 app（daemon_jobs kill 会话组 + 清理运行记录）。

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().runtime_stop(project_id)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.runtime_stop",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.runtime_stop",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/runtime/smoke", response_model=StatusResponse)
async def smoke_test_generated_app(project_id: str, body: Dict[str, Any] = {},
                                   _auth: str = Depends(require_builder_access)):
    """生成 app 冒烟测试：detect → launch → HTTP 健康探测 → 报告（keep_alive=false 默认测试后停止）。

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    keep_alive = bool((body or {}).get("keep_alive", False))
    out = await _get_svc().runtime_smoke(project_id, keep_alive=keep_alive)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.runtime_smoke",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.runtime_smoke",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/runtime/real-tests", response_model=StatusResponse)
async def real_tests_generated_app(project_id: str, body: Dict[str, Any] = {},
                                   _auth: str = Depends(require_builder_access)):
    """测试经理真实测试：递归发现生成物测试用例（backend/tests/ 等）→ 可写临时目录跑 pytest。

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    install_deps = bool((body or {}).get("install_deps", True))
    out = await _get_svc().runtime_real_tests(project_id, install_deps=install_deps)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.runtime_real_tests",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.runtime_real_tests",
            exc_info=True,
        )
    return out


@router.post("/projects/{project_id}/runtime/auto-repair", response_model=StatusResponse)
async def auto_repair_generated_app(project_id: str, body: Dict[str, Any] = {},
                                    _auth: str = Depends(require_builder_access)):
    """自动修复闭环：真实测试失败 → LLM 修复生成代码 → 写回部署目录 → 重跑验证。

    Args:
        project_id: project 标识。
        body: 请求体。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    from builder.app_runtime import MAX_REPAIR_ATTEMPTS
    raw = int((body or {}).get("max_rounds", MAX_REPAIR_ATTEMPTS))
    max_rounds = max(1, min(raw, MAX_REPAIR_ATTEMPTS))
    out = await _get_svc().runtime_auto_repair(project_id, max_rounds=max_rounds)
    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.runtime_auto_repair",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.runtime_auto_repair",
            exc_info=True,
        )
    return out


@router.get("/agent-insight/{agent_id}", response_model=StatusResponse)
async def get_agent_insight(agent_id: str, _auth: str = Depends(require_builder_access)):
    """Get insight metrics for a single agent.

    Args:
        agent_id: Agent ID。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().get_agent_insight(agent_id)


@router.get("/agent-insights", response_model=StatusResponse)
async def list_agent_insights(_auth: str = Depends(require_builder_access)):
    """Get insight metrics for all agents.

    Args:
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().list_agent_insights()


@router.post("/agent-insights/refresh", response_model=StatusResponse)
async def refresh_agent_insights(_auth: str = Depends(require_builder_access)):
    """Refresh agent insight metrics.

    Args:
        _auth: 鉴权依赖注入（通常未使用）。
    """
    out = await _get_svc().refresh_agent_insights()
    try:
        from core.api.core_facade import note_external_resume
        import uuid as _uuid

        sid = f"agent-insights-{_uuid.uuid4().hex[:8]}"
        note_external_resume(
            sid,
            source="builder.agent_insights.refresh",
            run_id=sid,
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.agent_insights.refresh",
            exc_info=True,
        )
    return out


@router.get("/projects/{project_id}/health-report", response_model=StatusResponse)
async def get_project_health_report(project_id: str, _auth: str = Depends(require_builder_access)):
    """Get pipeline health report with per-stage dimensional scores.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return await _get_svc().get_health_report(project_id)


@router.get("/projects/{project_id}/export", response_model=StatusResponse)
async def export_project_state(project_id: str, _auth: str = Depends(require_builder_access)):
    """Export full project execution state as downloadable JSON.

    Args:
        project_id: project 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    state = await _get_svc().get_project_state(project_id)
    return JSONResponse(
        content=state,
        headers={"Content-Disposition": f'attachment; filename="aiplat_{project_id}_export.json"'}
    )


@router.post("/projects/{project_id}/sign", response_model=StatusResponse)
async def sign_project(project_id: str, req: Dict[str, Any], _auth: str = Depends(require_admin_access)):
    """Sign a project directory with an Ed25519 private key.

    Args:
        project_id: project 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    private_key = str(req.get("private_key") or "").strip()
    if not private_key:
        raise HTTPException(status_code=400, detail="private_key is required")

    proj = _get_svc()._projects.get(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="project not found")

    try:
        from core.api.core_facade import sign_skill as sign_proj  # v2.5: canonical path
        import hashlib

        # Compute project integrity from the per-project JSON
        proj_dir = Path(get_aiplat_home()) / "projects" / project_id
        proj_dir.mkdir(parents=True, exist_ok=True)
        proj_json = proj_dir / "project.json"

        # Save project to directory first
        _get_svc()._save_projects()

        # Compute hash of project.json
        h = hashlib.sha256()
        if proj_json.exists():
            h.update(proj_json.read_bytes())
        bundle_sha256 = h.hexdigest()

        version = req.get("version") or proj.get("version", "0.1.0")
        signature = sign_proj(private_key=private_key, skill_id=project_id, version=str(version), bundle_sha256=bundle_sha256)

        manifest_path = proj_dir / "PROJECT.manifest.json"
        manifest = {}
        if manifest_path.exists():
            try:
                manifest = _json.loads(manifest_path.read_text(encoding="utf-8"))
            except Exception:
                _log.warning("无法解析项目 manifest JSON: %s", manifest_path, exc_info=True)
        manifest["signature"] = signature
        manifest["version"] = str(version)
        manifest_path.write_text(_json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid private key: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Signing failed: {str(e)}")

    try:
        from core.api.core_facade import note_external_resume

        sid = str(project_id)
        note_external_resume(
            sid,
            source="builder.projects.sign",
            run_id=sid,
            extra={"version": str(version)},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on builder.projects.sign",
            exc_info=True,
        )
    return {"status": "signed", "bundle_sha256": bundle_sha256, "version": str(version), "signature": signature}
