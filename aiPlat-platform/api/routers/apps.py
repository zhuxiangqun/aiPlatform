"""
Apps API router — publish, chat, api, webhook for workflows.
"""
from __future__ import annotations

from api.schemas_response import StatusResponse
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Header, Request

from auth.deps import require_auth
from auth.studio_register_auth import require_studio_register_auth
from builder.builder_app_service import AppService

router = APIRouter(prefix="/platform/apps", tags=["apps"])
# Vite / apiClient 走 /api/platform/apps；模块 API（fde/eval/…）也挂在该前缀下。
# 只别名精确的 list/create，避免 GET /{app_id} 抢占 /api/platform/apps/fde。
api_apps_collection_router = APIRouter(prefix="/api/platform/apps", tags=["apps"])
_svc = AppService()


# ── Manage ──

@router.get("", response_model=StatusResponse)
@api_apps_collection_router.get("", response_model=StatusResponse)
async def list_apps(_auth: str = Depends(require_auth)):
    """列出 apps。

    Args:
        _auth: 鉴权依赖注入（通常未使用）。
    """
    return {"apps": await _svc.list(), "total": 0}


@router.get("/{app_id}", response_model=StatusResponse)
async def get_app(app_id: str, _auth: str = Depends(require_auth)):
    """获取 app。

    Args:
        app_id: app 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    app = await _svc.get(app_id)
    if not app:
        raise HTTPException(404, detail="app not found")
    return app


@router.delete("/{app_id}", response_model=StatusResponse)
async def delete_app(app_id: str, _auth: str = Depends(require_auth)):
    """删除 app。

    Args:
        app_id: app 标识。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    await _svc.delete(app_id)
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(app_id)
        note_external_resume(
            sid,
            source="apps.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on apps.delete",
            exc_info=True,
        )
    return {"status": "deleted", "id": app_id}


# ── Create App ──

@router.post("", response_model=StatusResponse)
@api_apps_collection_router.post("", response_model=StatusResponse)
async def create_app(req: Dict[str, Any], _auth: str = Depends(require_auth)):
    """创建 app。

    Args:
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    try:
        app = await _svc.publish(
            workflow_id=str(req.get("workflow_id") or req.get("capability_id") or ""),
            name=str(req.get("name") or ""),
            mode=str(req.get("mode") or "chat"),
            description=str(req.get("description") or ""),
        )
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str((app or {}).get("id") or (app or {}).get("app_id") or req.get("name") or "")
            if sid:
                note_external_resume(
                    sid,
                    source="apps.create",
                    run_id=sid,
                )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on apps.create",
                exc_info=True,
            )
        return app
    except ValueError as e:
        raise HTTPException(400, detail=str(e))


# ── Studio Registration (server-to-server; token required by default) ──

@router.post("/register-from-studio", response_model=StatusResponse)
async def register_studio_app(req: Dict[str, Any], request: Request):
    """Studio 部署完成后注册应用。由 management studio.py 内部调用。

    Args:
        req: req 参数。
        request: FastAPI Request。
    """
    require_studio_register_auth(request)
    try:
        app = _svc.register_studio(
            app_id=str(req.get("app_id") or ""),
            name=str(req.get("name") or ""),
            project_id=str(req.get("project_id") or ""),
            app_url=str(req.get("app_url") or ""),
        )
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(req.get("app_id") or req.get("project_id") or "")
            if sid:
                note_external_resume(
                    sid,
                    source="apps.register_from_studio",
                    run_id=sid,
                )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on apps.register_from_studio",
                exc_info=True,
            )
        return app
    except ValueError as e:
        raise HTTPException(400, detail=str(e))


# ── API mode ──

@router.post("/{app_id}/run", response_model=StatusResponse)
async def run_api(app_id: str, req: Dict[str, Any], _auth: str = Depends(require_auth)):
    """run_api。

    Args:
        app_id: app 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    try:
        out = await _svc.run_api(app_id, req)
        # 为什么：默认路径 — apps.run 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            rid = str((out or {}).get("run_id") or "")
            sid = str(
                (req or {}).get("session_id")
                or rid
                or f"apps-run-{app_id}-{_uuid.uuid4().hex[:8]}"
            )
            note_external_resume(
                sid,
                source="apps.run",
                run_id=rid,
                extra={"app_id": str(app_id), "mode": str((out or {}).get("mode") or "api")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on apps.run",
                exc_info=True,
            )
        return out
    except ValueError as e:
        raise HTTPException(400, detail=str(e))


# ── Chat mode ──

@router.post("/{app_id}/chat", response_model=StatusResponse)
async def chat(app_id: str, req: Dict[str, Any], _auth: str = Depends(require_auth)):
    """chat。

    Args:
        app_id: app 标识。
        req: req 参数。
        _auth: 鉴权依赖注入（通常未使用）。
    """
    try:
        out = await _svc.run_chat(app_id, str(req.get("message") or ""))
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            sid = str(
                (req or {}).get("session_id")
                or (out or {}).get("session_id")
                or f"apps-chat-{app_id}-{_uuid.uuid4().hex[:8]}"
            )
            note_external_resume(
                sid,
                source="apps.chat",
                run_id=sid,
                extra={"app_id": str(app_id)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on apps.chat",
                exc_info=True,
            )
        return out
    except ValueError as e:
        raise HTTPException(400, detail=str(e))


# ── Webhook mode ──

@router.post("/{app_id}/hook", response_model=StatusResponse)
async def webhook(app_id: str, req: Request, body: Dict[str, Any] = None, x_webhook_secret: str = Header(None, alias="X-Webhook-Secret")):
    """webhook。

    Args:
        app_id: app 标识。
        req: req 参数。
        body: 请求体。
        x_webhook_secret: x_webhook_secret 参数。
    """
    try:
        if body is None:
            body = {}
        out = await _svc.run_webhook(app_id, str(x_webhook_secret or ""), body)
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            sid = str(
                (body or {}).get("session_id")
                or (out or {}).get("session_id")
                or f"apps-hook-{app_id}-{_uuid.uuid4().hex[:8]}"
            )
            note_external_resume(
                sid,
                source="apps.hook",
                run_id=sid,
                extra={"app_id": str(app_id)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on apps.hook",
                exc_info=True,
            )
        return out
    except ValueError as e:
        raise HTTPException(403 if "secret" in str(e) else 400, detail=str(e))
