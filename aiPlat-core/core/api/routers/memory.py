"""memory：模块接口。"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from core.api.deps import actor_from_http
from core.api.core_facade import KernelRuntime  # P0-A2: 经 CoreFacade
from core.api.core_facade import get_kernel_runtime  # P0-A2: 经 CoreFacade
from core.schemas_knowledge import SearchRequest
from core.schemas_memory import LongTermMemoryAddRequest, LongTermMemorySearchRequest, LongTermMemoryUpdateRequest, MessageCreateRequest, SessionCreateRequest

router = APIRouter()

RuntimeDep = Optional[KernelRuntime]


def _store(rt: RuntimeDep):
    return getattr(rt, "execution_store", None) if rt else None


def _memory_mgr(rt: RuntimeDep):
    return getattr(rt, "memory_manager", None) if rt else None


# ==================== Memory Management ====================


@router.get("/memory/sessions", response_model=Dict[str, Any])
async def list_sessions(http_request: Request, limit: int = 100, offset: int = 0, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """List memory sessions。

    Args:
        http_request: http_request 参数。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    store = _store(rt)
    if store:
        tenant_id = None
        try:
            tenant_id = actor_from_http(http_request, None).get("tenant_id")
        except Exception:
            tenant_id = None
        res = await store.list_memory_sessions(tenant_id=str(tenant_id) if tenant_id else None, limit=limit, offset=offset)
        out = []
        for s in res.get("items") or []:
            out.append(
                {
                    "session_id": s.get("id"),
                    "tenant_id": s.get("tenant_id"),
                    "metadata": s.get("metadata") or {},
                    "created_at": s.get("created_at"),
                    "updated_at": s.get("updated_at"),
                    "message_count": s.get("message_count") or 0,
                }
            )
        return {"sessions": out, "total": int(res.get("total") or 0)}

    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    sessions = await mm.list_sessions(limit=limit, offset=offset)
    result = []
    for s in sessions:
        result.append(
            {
                "session_id": s.id,
                "metadata": s.metadata,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "updated_at": s.last_activity.isoformat() if s.last_activity else None,
                "message_count": s.message_count,
            }
        )
    counts = mm.get_session_count()
    return {"sessions": result, "total": counts["total"]}


@router.post("/memory/sessions", response_model=Dict[str, Any])
async def create_session(request: SessionCreateRequest, http_request: Request, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Create memory session。

    Args:
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    meta = request.metadata or {}
    store = _store(rt)
    if store:
        actor0 = actor_from_http(http_request, {"context": meta} if isinstance(meta, dict) else None)
        tid = actor0.get("tenant_id")
        uid = meta.get("user_id") if isinstance(meta, dict) else None
        if not uid:
            uid = actor0.get("actor_id") or "system"
        if isinstance(meta, dict):
            meta.setdefault("tenant_id", tid)
            meta.setdefault("actor_id", actor0.get("actor_id"))
            meta.setdefault("actor_role", actor0.get("actor_role"))
        session = await store.create_memory_session(
            tenant_id=str(tid) if tid else None,
            user_id=str(uid),
            agent_type=str(meta.get("agent_type", "default")),
            session_type=str(meta.get("session_type", "session")),
            metadata=meta,
            session_id=request.session_id,
        )
        # 为什么：默认路径 — memory session create 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(session.get("id") or "")
            if sid:
                note_external_resume(
                    sid,
                    source="memory.sessions.create",
                    run_id=sid,
                )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on memory.sessions.create",
                exc_info=True,
            )
        return {"session_id": session.get("id"), "status": "created"}

    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    session = await mm.create_session(
        agent_type=meta.get("agent_type", "default"),
        user_id=meta.get("user_id", "system"),
        session_type=meta.get("session_type", "short_term"),
        metadata=meta,
    )
    # 为什么：默认路径 — memory session create（MemoryManager 路径）登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(session.id)
        note_external_resume(
            sid,
            source="memory.sessions.create",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.sessions.create",
            exc_info=True,
        )
    return {"session_id": session.id, "status": "created"}


@router.get("/memory/sessions/{session_id}", response_model=Dict[str, Any])
async def get_session(session_id: str, http_request: Request, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Get session details。

    Args:
        session_id: 会话 ID。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if store:
        actor0 = actor_from_http(http_request, None)
        tid = actor0.get("tenant_id")
        session = await store.get_memory_session(session_id=session_id)
        if not session or (tid and str(session.get("tenant_id") or "") != str(tid)):
            raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
        msgs = await store.list_memory_messages(session_id=session_id, tenant_id=str(tid) if tid else None, limit=200, offset=0)
        return {
            "session_id": session_id,
            "messages": [
                {
                    "role": m.get("role"),
                    "content": m.get("content"),
                    "timestamp": m.get("created_at"),
                    "source_run_id": m.get("source_run_id"),
                    "run_id": m.get("run_id"),
                    "sensitivity": m.get("sensitivity"),
                }
                for m in (msgs.get("items") or [])
            ],
            "metadata": session.get("metadata") or {},
            "message_count": int(msgs.get("total") or 0),
            "tenant_id": session.get("tenant_id"),
        }

    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    session = await mm.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    messages = await mm.get_messages(session_id)
    return {
        "session_id": session_id,
        "messages": [{"role": m.role, "content": m.content, "timestamp": m.created_at.isoformat() if m.created_at else None} for m in messages],
        "metadata": session.metadata,
        "message_count": len(messages),
    }


@router.delete("/memory/sessions/{session_id}", response_model=Dict[str, Any])
async def delete_session(session_id: str, http_request: Request, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Delete session。

    Args:
        session_id: 会话 ID。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if store:
        actor0 = actor_from_http(http_request, None)
        tid = actor0.get("tenant_id")
        session = await store.get_memory_session(session_id=session_id)
        if not session or (tid and str(session.get("tenant_id") or "") != str(tid)):
            raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
        success = await store.delete_memory_session(session_id=session_id)
    else:
        mm = _memory_mgr(rt)
        if not mm:
            raise HTTPException(status_code=503, detail="MemoryManager not initialized")
        success = await mm.delete_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    # 为什么：默认路径 — memory session delete 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(session_id)
        note_external_resume(
            sid,
            source="memory.sessions.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.sessions.delete",
            exc_info=True,
        )
    return {"status": "deleted", "session_id": session_id}


@router.get("/memory/sessions/{session_id}/context", response_model=Dict[str, Any])
async def get_session_context(session_id: str, http_request: Request, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Get session context。

    Args:
        session_id: 会话 ID。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if store:
        actor0 = actor_from_http(http_request, None)
        tid = actor0.get("tenant_id")
        session = await store.get_memory_session(session_id=session_id)
        if not session or (tid and str(session.get("tenant_id") or "") != str(tid)):
            raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
        msgs = await store.list_memory_messages(session_id=session_id, tenant_id=str(tid) if tid else None, limit=200, offset=0)
        return {"session_id": session_id, "context": {"messages": msgs.get("items") or [], "message_count": int(msgs.get("total") or 0)}}

    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    context = await mm.get_context(session_id)
    if not context:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    return {"session_id": session_id, "context": {"messages": context.get("messages", []), "message_count": len(context.get("messages", []))}}


@router.post("/memory/sessions/{session_id}/messages", response_model=Dict[str, Any])
async def add_message(session_id: str, request: MessageCreateRequest, http_request: Request, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Add message to session。

    Args:
        session_id: 会话 ID。
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if store:
        actor0 = actor_from_http(http_request, None)
        tid = actor0.get("tenant_id")
        session = await store.get_memory_session(session_id=session_id)
        if not session or (tid and str(session.get("tenant_id") or "") != str(tid)):
            raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
        msg = await store.add_memory_message(
            tenant_id=str(tid) if tid else None,
            session_id=session_id,
            user_id=str(actor0.get("actor_id") or session.get("user_id") or "system"),
            role=request.role,
            content=request.content,
            metadata=None,
        )
        out = {"status": "added", "message": {"role": msg.get("role"), "content": msg.get("content"), "timestamp": msg.get("created_at")}}
        # 为什么：默认路径 — memory session message add 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(session_id)
            note_external_resume(
                sid,
                source="memory.sessions.messages.add",
                run_id=sid,
                extra={"role": str(request.role or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on memory.sessions.messages.add",
                exc_info=True,
            )
        return out

    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    session = await mm.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    message = await mm.add_message(session_id=session_id, role=request.role, content=request.content, metadata=request.metadata)
    out = {"status": "added", "message": {"role": message.role, "content": message.content, "timestamp": message.created_at.isoformat() if message.created_at else None}}
    # 为什么：默认路径 — memory session message add 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(session_id)
        note_external_resume(
            sid,
            source="memory.sessions.messages.add",
            run_id=sid,
            extra={"role": str(request.role or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.sessions.messages.add",
            exc_info=True,
        )
    return out


@router.post("/memory/search", response_model=Dict[str, Any])
async def search_memory(request: SearchRequest, http_request: Request, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Search memory。

    Args:
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if store:
        actor0 = actor_from_http(http_request, None)
        tid = actor0.get("tenant_id")
        res = await store.search_memory_messages(
            query=request.query,
            user_id=None,
            tenant_id=str(tid) if tid else None,
            limit=int(request.limit or 10),
            offset=0,
        )
        return {"results": res.get("items") or [], "total": int(res.get("total") or 0)}

    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    results = await mm.search_memory(request.query, request.limit)
    return {"results": results, "total": len(results)}


@router.get("/memory/team-brain", response_model=Dict[str, Any])
async def get_team_brain(
    query: str = "",
    limit: int = 20,
    http_request: Request = None,
):
    """Team Brain：跨 Agent 共享解法列表 / Auto-Recall 预览（Hivemind 对齐薄聚合）。

    Args:
        query: 查询。
        limit: 返回条数上限。
        http_request: http_request 参数。
    """
    from core.api.core_facade import recall_team_brain, team_brain_status

    q = (query or "").strip()
    items = recall_team_brain(q, limit=max(1, min(int(limit or 20), 50)))
    return {
        "status": "ok",
        "query": q,
        "items": items,
        "total": len(items),
        "stats": team_brain_status(),
    }


@router.post("/memory/team-brain", response_model=Dict[str, Any])
async def post_team_brain_solution(request: dict, http_request: Request = None):
    """登记一条人工团队解法（供其他 Agent Auto-Recall）。

    Args:
        request: FastAPI Request。
        http_request: http_request 参数。
    """
    from core.api.core_facade import publish_team_brain_manual

    body = request if isinstance(request, dict) else {}
    title = str(body.get("title") or "").strip()
    summary = str(body.get("summary") or body.get("content") or "").strip()
    if not title or not summary:
        raise HTTPException(status_code=400, detail="title and summary are required")
    actor0 = actor_from_http(http_request, body) if http_request is not None else {}
    rec = publish_team_brain_manual(
        title=title,
        summary=summary,
        source_agent=str(actor0.get("actor_id") or body.get("source_agent") or "manual"),
        keywords=body.get("keywords") if isinstance(body.get("keywords"), list) else None,
    )
    # 为什么：默认路径 — team-brain publish 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str((rec or {}).get("id") or title)[:200]
        note_external_resume(
            sid,
            source="memory.team_brain.publish",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.team_brain.publish",
            exc_info=True,
        )
    return {"status": "published", "learning": rec}


@router.post("/memory/ide-capture", response_model=Dict[str, Any])
async def post_ide_capture(request: dict, http_request: Request = None):
    """IDE/Cursor/CC 旁路捕获：{prompt,tools,result,success,tags} → Team Brain（可选 Wiki）。

    Args:
        request: FastAPI Request。
        http_request: http_request 参数。
    """
    from core.api.core_facade import ingest_ide_capture

    body = request if isinstance(request, dict) else {}
    prompt = str(body.get("prompt") or body.get("title") or "").strip()
    result = str(body.get("result") or body.get("summary") or body.get("content") or "").strip()
    if not prompt and not result:
        raise HTTPException(status_code=400, detail="prompt or result is required")
    actor0 = actor_from_http(http_request, body) if http_request is not None else {}
    tools = body.get("tools") if isinstance(body.get("tools"), list) else None
    tags = body.get("tags") if isinstance(body.get("tags"), list) else None
    out = ingest_ide_capture(
        prompt=prompt,
        result=result,
        tools=tools,
        success=bool(body.get("success", True)),
        tags=tags,
        source=str(body.get("source") or actor0.get("actor_id") or "ide"),
        session_id=str(body.get("session_id") or ""),
        write_wiki=bool(body.get("write_wiki", False)),
    )
    if not out.get("ok"):
        raise HTTPException(status_code=400, detail=out.get("reason") or "capture_failed")
    # 为什么：默认路径 — IDE capture 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(body.get("session_id") or out.get("id") or "ide-capture")[:200]
        note_external_resume(
            sid,
            source="memory.ide_capture",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.ide_capture",
            exc_info=True,
        )
    return {"status": "ok", **out}


@router.get("/memory/pins", response_model=Dict[str, Any])
async def list_memory_pins(http_request: Request, session_id: Optional[str] = None, limit: int = 100, offset: int = 0, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """列出 memory_pins。

    Args:
        http_request: http_request 参数。
        session_id: 会话 ID。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    tenant_id = None
    try:
        tenant_id = actor_from_http(http_request, None).get("tenant_id")
    except Exception:
        tenant_id = None
    return await store.list_memory_pins(tenant_id=str(tenant_id) if tenant_id else None, session_id=session_id, limit=limit, offset=offset)


@router.post("/memory/pins", response_model=Dict[str, Any])
async def pin_memory(request: dict, http_request: Request, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """pin_memory。

    Args:
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    actor0 = actor_from_http(http_request, request if isinstance(request, dict) else None)
    tenant_id = actor0.get("tenant_id")
    session_id = (request or {}).get("session_id")
    message_id = (request or {}).get("message_id")
    if not session_id or not message_id:
        raise HTTPException(status_code=400, detail="session_id and message_id are required")
    note = (request or {}).get("note")
    rec = await store.pin_memory_message(
        tenant_id=str(tenant_id) if tenant_id else None,
        session_id=str(session_id),
        message_id=str(message_id),
        created_by=str(actor0.get("actor_id") or "system"),
        note=str(note) if note else None,
    )
    # 为什么：默认路径 — memory pin 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(session_id)
        note_external_resume(
            sid,
            source="memory.pins.create",
            run_id=sid,
            extra={"message_id": str(message_id)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.pins.create",
            exc_info=True,
        )
    return {"status": "pinned", "pin": rec}


@router.delete("/memory/pins/{message_id}", response_model=Dict[str, Any])
async def unpin_memory(message_id: str, http_request: Request, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """unpin_memory。

    Args:
        message_id: message 标识。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    actor0 = actor_from_http(http_request, None)
    tenant_id = actor0.get("tenant_id")
    ok = await store.unpin_memory_message(tenant_id=str(tenant_id) if tenant_id else None, message_id=str(message_id))
    if not ok:
        raise HTTPException(status_code=404, detail="pin_not_found")
    # 为什么：默认路径 — memory pin delete 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(message_id)
        note_external_resume(
            sid,
            source="memory.pins.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.pins.delete",
            exc_info=True,
        )
    return {"status": "unpinned", "message_id": str(message_id)}


@router.get("/memory/stats", response_model=Dict[str, Any])
async def get_memory_stats(rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Get memory statistics。

    Args:
        rt: rt 参数。
    """
    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    stats = await mm.get_stats()
    counts = mm.get_session_count()
    return {
        "total_sessions": stats.total_sessions,
        "active_sessions": stats.active_sessions,
        "idle_sessions": stats.idle_sessions,
        "ended_sessions": stats.ended_sessions,
        "total_messages": stats.total_messages,
        "storage_size_mb": stats.storage_size_mb,
        "today_queries": stats.today_queries,
    }


@router.post("/memory/cleanup", response_model=Dict[str, Any])
async def cleanup_memory(request: dict, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Cleanup memory。

    Args:
        request: FastAPI Request。
        rt: rt 参数。
    """
    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    max_messages = request.get("max_messages", 100)
    cleaned = await mm.cleanup_memory(max_messages)
    # 为什么：默认路径 — memory cleanup 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str((request or {}).get("session_id") or "memory-cleanup")
        note_external_resume(
            sid,
            source="memory.cleanup",
            run_id=sid,
            extra={"sessions_cleaned": cleaned},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.cleanup",
            exc_info=True,
        )
    return {"status": "cleaned", "sessions_cleaned": cleaned}


@router.get("/memory/export", response_model=Dict[str, Any])
async def export_memory(rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Export complete memory snapshot for migration or backup.

    Args:
        rt: rt 参数。
    """
    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    try:
        data = await mm.export_all()
        data["stats"] = {
            "active_sessions": mm.get_session_count().get("active", 0),
            "total_sessions": mm.get_session_count().get("total", 0),
        }
        return data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"export_failed: {e}")


@router.post("/memory/import", response_model=Dict[str, Any])
async def import_memory(request: dict, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Import memory from a previously exported JSON snapshot.

    Args:
        request: FastAPI Request。
        rt: rt 参数。
    """
    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    data = request.get("data")
    if not data or not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="missing 'data' field with memory json")
    merge = request.get("merge", False)
    try:
        summary = await mm.import_from(data, merge=merge)
        # 为什么：默认路径 — memory import 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str((request or {}).get("session_id") or "memory-import")
            note_external_resume(
                sid,
                source="memory.import",
                run_id=sid,
                extra={"merge": bool(merge)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on memory.import",
                exc_info=True,
            )
        return {"status": "imported", "summary": summary}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"import_failed: {e}")


@router.post("/memory/import/validate", response_model=Dict[str, Any])
async def validate_import(request: dict, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Dry-run validate a memory import without applying it.

    Args:
        request: FastAPI Request。
        rt: rt 参数。
    """
    data = request.get("data")
    if not data or not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="missing 'data' field")
    memory = data.get("memory", {})
    version = data.get("version", "unknown")
    warnings = []
    if version != "1.0":
        warnings.append(f"version mismatch: expected 1.0, got {version}")
    return {
        "valid": True,
        "version": version,
        "preview": {
            "semantic_items": len(memory.get("semantic", [])),
            "task_skills": len(memory.get("task_skills", [])),
            "sessions": len(memory.get("sessions", [])),
            "episodic_has_summary": bool(memory.get("episodic", {}).get("summary")),
        },
        "warnings": warnings,
    }


@router.get("/memory/inspect", response_model=Dict[str, Any])
async def inspect_memory(namespace: str = "", rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Inspect memory contents for diagnostics.

    Args:
        namespace: namespace 参数。
        rt: rt 参数。
    """
    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    try:
        return await mm.inspect(namespace=namespace)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"inspect_failed: {e}")


# ==================== Long-term Memory ====================


@router.post("/memory/longterm", response_model=Dict[str, Any])
async def add_long_term_memory(request: LongTermMemoryAddRequest, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """add_long_term_memory。

    Args:
        request: FastAPI Request。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    # 保持与 legacy server.py 一致：透传 key，并直接返回 ExecutionStore 的结果（若有）
    out = await store.add_long_term_memory(
        user_id=request.user_id or "system",
        key=request.key,
        content=request.content,
        metadata=request.metadata or {},
    )
    # 为什么：默认路径 — longterm memory add 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(request.key or request.user_id or "memory-longterm")
        note_external_resume(
            sid,
            source="memory.longterm.add",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.longterm.add",
            exc_info=True,
        )
    return out


@router.post("/memory/longterm/search", response_model=Dict[str, Any])
async def search_long_term_memory(request: LongTermMemorySearchRequest, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """search_long_term_memory。

    Args:
        request: FastAPI Request。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    items = await store.search_long_term_memory(
        user_id=request.user_id or "system",
        query=request.query,
        limit=request.limit,
    )
    return {"items": items, "total": len(items)}


@router.get("/memory/longterm", response_model=Dict[str, Any])
async def list_long_term_memories(
    user_id: str = "system", limit: int = 50, offset: int = 0,
    source_tag: Optional[str] = None,
    min_trust: Optional[float] = None,
    date_from: Optional[float] = None,
    date_to: Optional[float] = None,
    rt: RuntimeDep = Depends(get_kernel_runtime),
):
    """Phase 40: List all long-term memories for a user.

    Args:
        user_id: 用户 ID。
        limit: 返回条数上限。
        offset: 分页偏移。
        source_tag: source_tag 参数。
        min_trust: min_trust 参数。
        date_from: date_from 参数。
        date_to: date_to 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    items = await store.list_long_term_memories_filtered(
        user_id=user_id, limit=limit, offset=offset,
        source_tag=source_tag, min_trust=min_trust,
        date_from=date_from, date_to=date_to,
    )
    return {"items": items, "total": len(items)}


@router.put("/memory/longterm/{memory_id}", response_model=Dict[str, Any])
async def update_long_term_memory(
    memory_id: str, request: LongTermMemoryUpdateRequest,
    rt: RuntimeDep = Depends(get_kernel_runtime),
):
    """Phase 40: Update a long-term memory entry.

    Args:
        memory_id: memory 标识。
        request: FastAPI Request。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    try:
        out = await store.update_long_term_memory(
            memory_id=memory_id,
            content=request.content,
            key=request.key,
            metadata=request.metadata,
        )
        # 为什么：默认路径 — memory longterm update 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(memory_id)
            note_external_resume(
                sid,
                source="memory.longterm.update",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on memory.longterm.update",
                exc_info=True,
            )
        return out
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/memory/longterm/{memory_id}", response_model=Dict[str, Any])
async def delete_long_term_memory(
    memory_id: str, rt: RuntimeDep = Depends(get_kernel_runtime),
):
    """Phase 40: Delete a long-term memory entry.

    Args:
        memory_id: memory 标识。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    ok = await store.delete_long_term_memory(memory_id=memory_id)
    # 为什么：默认路径 — memory longterm delete 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(memory_id)
        note_external_resume(
            sid,
            source="memory.longterm.delete",
            run_id=sid,
            extra={"deleted": bool(ok)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.longterm.delete",
            exc_info=True,
        )
    return {"deleted": ok, "memory_id": memory_id}


# ==================== Semantic Memory ====================


@router.delete("/memory/semantic/{key}", response_model=Dict[str, Any])
async def forget_semantic(key: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Phase 40: Soft-delete a semantic memory entry.

    Args:
        key: key 参数。
        rt: rt 参数。
    """
    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    ok = await mm.forget_semantic(key)
    # 为什么：默认路径 — memory semantic forget 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(key)
        note_external_resume(
            sid,
            source="memory.semantic.forget",
            run_id=sid,
            extra={"deleted": bool(ok)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.semantic.forget",
            exc_info=True,
        )
    return {"deleted": ok, "key": key}


@router.post("/memory/semantic/{key}/recover", response_model=Dict[str, Any])
async def recover_semantic(key: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Phase 40: Recover a soft-deleted semantic memory entry.

    Args:
        key: key 参数。
        rt: rt 参数。
    """
    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    ok = await mm.recover_semantic(key)
    # 为什么：默认路径 — semantic memory recover 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(key)
        note_external_resume(
            sid,
            source="memory.semantic.recover",
            run_id=sid,
            extra={"recovered": bool(ok)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.semantic.recover",
            exc_info=True,
        )
    return {"recovered": ok, "key": key}


@router.post("/memory/semantic/search", response_model=Dict[str, Any])
async def search_semantic(request: SearchRequest, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Phase 40: Search semantic memories with provenance fields.

    Args:
        request: FastAPI Request。
        rt: rt 参数。
    """
    mm = _memory_mgr(rt)
    if not mm:
        raise HTTPException(status_code=503, detail="MemoryManager not initialized")
    items = await mm.search_semantic(request.query, top_k=getattr(request, 'limit', 10))
    return {"items": items, "total": len(items)}


# ==================== Memory Rules ====================


@router.get("/memory/rules", response_model=Dict[str, Any])
async def get_memory_rules():
    """Phase 40: Load user-configurable memory rules (ignore_greetings, capture_errors, etc.)."""
    from core.harness.memory.manager import MemoryManager
    return MemoryManager.load_memory_rules()


@router.put("/memory/rules", response_model=Dict[str, Any])
async def update_memory_rules(request: Dict[str, Any]):
    """Phase 40: Save user memory rules. Accepts partial updates.

    Args:
        request: FastAPI Request。
    """
    from core.harness.memory.manager import MemoryManager
    MemoryManager.save_memory_rules(request)
    # 为什么：默认路径 — memory rules update 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = "memory.rules"
        note_external_resume(
            sid,
            source="memory.rules.update",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on memory.rules.update",
            exc_info=True,
        )
    return MemoryManager.load_memory_rules()
