"""
Platform Conversations routes — conversation session CRUD.

Migrated from aiPlat-core/core/api/routers/conversations.py per architecture contract.
"""
from __future__ import annotations
import logging


from typing import Annotated, Any, Optional, Dict

from fastapi import APIRouter, Depends, HTTPException, Request

from core.api.deps import actor_from_http
from core.api.utils.run_contract import wrap_execution_result_as_run_summary
from core.api.facades.runtime_facade import KernelRuntime, ExecutionRequest, get_kernel_runtime
from core.api.facades.service_facade import create_conversation_service
from core.api.facades.service_facade import normalize_conversation_scope
from core.api.core_facade import best_model_for_purpose, DomainRouter  # v2.5
from core.schemas_conversations import (
    ConversationCreateRequest,
    ConversationQueryRequest,
    ConversationScopeUpdateRequest,
)
from api.schemas_response import (
    StatusResponse,
    ConversationResponse,
    ConversationListResponse,
    ConversationScopeUpdateResponse,
    ConversationQueryResponse,
)

router = APIRouter(prefix="/platform", tags=["conversations"])

RuntimeDep = Annotated[Optional[KernelRuntime], Depends(get_kernel_runtime)]


def _ensure_runtime() -> None:
    """Lazily initialize KernelRuntime in the platform process when needed."""
    rt = get_kernel_runtime()
    if rt is None:
        _init_platform_runtime()


def _init_platform_runtime() -> None:
    """Bootstrap a minimal KernelRuntime in the platform process."""
    import os
    from core.api.core_facade import AgentManager  # v2.5
    from core.api.core_facade import SkillManager  # v2.5
    from core.api.core_facade import ExecutionStore, ExecutionStoreConfig  # v2.5
    from core.api.core_facade import AgentDiscovery, AgentLoader, AgentRegistry, get_agent_registry  # P0-B4: 统一入口

    db_path = os.path.expanduser(os.getenv("AIPLAT_EXECUTION_DB_PATH", "~/.aiplat/aiplat_executions.sqlite3"))
    store = ExecutionStore(ExecutionStoreConfig(db_path=db_path))
    agent_mgr = AgentManager(seed=False, scope="engine")
    ws_agent_mgr = AgentManager(seed=False, scope="workspace", reserved_ids=set(agent_mgr.get_agent_ids()))
    skill_mgr = SkillManager(seed=False, scope="engine")

    # Seed AgentRegistry with discovered agents (needed by HarnessIntegration._execute_agent)
    agent_reg = get_agent_registry()
    discovery = AgentDiscovery(agent_manager=agent_mgr, workspace_agent_manager=ws_agent_mgr)
    loader = AgentLoader(registry=agent_reg)
    discovered = discovery.discover_all()
    for da in discovered:
        agent = loader.load(da)
        if agent:
            agent_reg.register(
                da.agent_id,
                agent,
                {"model": da.model or best_model_for_purpose("chat")},
                metadata=da,
                skills=da.skills or [],
                tools=da.tools or [],
                category=da.category or "",
                tags=da.tags or [],
            )

    rt = KernelRuntime(
        agent_manager=agent_mgr,
        skill_manager=skill_mgr,
        execution_store=store,
        workspace_agent_manager=ws_agent_mgr,
    )
    from core.api.core_facade import set_kernel_runtime  # v2.5: canonical path
    from core.api.core_facade import get_harness  # v2.5: canonical path
    set_kernel_runtime(rt)
    harness = get_harness()
    harness.attach_runtime(rt)


def _svc(rt: Optional[KernelRuntime]):
    store = getattr(rt, "execution_store", None) if rt else None
    return create_conversation_service(store)


@router.post("/conversations", response_model=ConversationResponse)
async def create_conversation(request: ConversationCreateRequest, http_request: Request, rt: RuntimeDep = None):
    """创建 conversation。

    Args:
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    actor = actor_from_http(http_request, request.model_dump())
    tenant_id = str(request.tenant_id or actor.get("tenant_id") or DomainRouter.default_tenant())
    user_id = str(request.user_id or actor.get("actor_id") or "system")
    out = await _svc(rt).create_conversation_session(
        tenant_id=tenant_id,
        user_id=user_id,
        title=request.title or "资料对话",
        scope=(request.scope.model_dump(exclude_none=True) if request.scope else {"collection_id": DomainRouter.default_collection(), "doc_ids": []}),
        profile=request.profile.model_dump(exclude_none=True) if request.profile else {"citation_required": True, "answer_style": "concise", "language": "zh-CN"},
        agent_type=request.agent_type or "materials_chat",
    )
    try:
        from core.api.core_facade import note_external_resume

        sid = str((out or {}).get("session_id") or "")
        if sid:
            note_external_resume(
                sid,
                source="platform.conversations.create",
                run_id=sid,
            )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on platform.conversations.create",
            exc_info=True,
        )
    return out


@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(http_request: Request, user_id: Optional[str] = None, limit: int = 100, offset: int = 0, rt: RuntimeDep = None):
    """列出 conversations。

    Args:
        http_request: http_request 参数。
        user_id: 用户 ID。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    actor = actor_from_http(http_request, {})
    tenant_id = str(actor.get("tenant_id") or DomainRouter.default_tenant())
    uid = str(user_id or actor.get("actor_id") or "system")
    return await _svc(rt).list_conversation_sessions(tenant_id=tenant_id, user_id=uid, limit=limit, offset=offset)


@router.get("/conversations/{session_id}", response_model=ConversationResponse)
async def get_conversation(session_id: str, rt: RuntimeDep = None):
    """获取 conversation。

    Args:
        session_id: 会话 ID。
        rt: rt 参数。
    """
    try:
        return await _svc(rt).get_conversation_session(session_id=session_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="conversation_not_found")


@router.put("/conversations/{session_id}/scope", response_model=ConversationScopeUpdateResponse)
async def update_conversation_scope(session_id: str, request: ConversationScopeUpdateRequest, http_request: Request, rt: RuntimeDep = None):
    """更新 conversation_scope。

    Args:
        session_id: 会话 ID。
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    actor = actor_from_http(http_request, request.model_dump())
    tenant_id = str(actor.get("tenant_id") or DomainRouter.default_tenant())
    user_id = str(actor.get("actor_id") or "system")
    current = await _svc(rt).get_conversation_session(session_id=session_id)
    scope = normalize_conversation_scope(request.model_dump(exclude_none=True), fallback=current.get("scope") or {})
    out = await _svc(rt).set_conversation_scope(
        session_id=session_id,
        tenant_id=tenant_id,
        user_id=user_id,
        title=current.get("title"),
        scope=scope,
        profile=current.get("profile") or {},
    )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(session_id)
        note_external_resume(
            sid,
            source="platform.conversations.scope",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on platform.conversations.scope",
            exc_info=True,
        )
    return {"ok": True, "scope": out}


@router.post("/conversations/{session_id}/query", response_model=ConversationQueryResponse)
async def query_conversation(session_id: str, request: ConversationQueryRequest, http_request: Request, rt: RuntimeDep = None):
    """query_conversation。

    Args:
        session_id: 会话 ID。
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    actor = actor_from_http(http_request, request.model_dump())
    tenant_id = str(actor.get("tenant_id") or DomainRouter.default_tenant())
    user_id = str(request.user_id or actor.get("actor_id") or "system")
    svc = _svc(rt)
    convo = await svc.get_conversation_session(session_id=session_id)
    scope_applied = normalize_conversation_scope(
        request.scope_override.model_dump(exclude_none=True) if request.scope_override else convo.get("scope") or {},
        fallback=convo.get("scope") or {},
    )
    await svc.append_conversation_user_message(
        tenant_id=tenant_id,
        session_id=session_id,
        user_id=user_id,
        content=str(request.message or "").strip(),
    )
    payload: dict[str, Any] = {
        "session_id": session_id,
        "user_id": user_id,
        "message": str(request.message or "").strip(),
        "scope": scope_applied,
        "messages": [
            {"role": "user", "content": str(request.message or "").strip()},
        ],
        "options": request.options.model_dump() if request.options else {"citation_required": True, "max_citations": 8, "top_k": 8, "language": "zh-CN"},
        "context": {
            "tenant_id": tenant_id,
            "actor_id": user_id,
            "session_id": session_id,
            "scope": scope_applied,
            "profile": convo.get("profile") or {},
            "options": request.options.model_dump() if request.options else {"citation_required": True, "max_citations": 8, "top_k": 8, "language": "zh-CN"},
        },
    }
    # Execute via HTTP call to core gateway (instead of direct in-process harness call)
    import os
    import httpx as _httpx
    from auth.request_identity import service_to_core_identity_headers

    core_url = os.getenv("AIPLAT_CORE_URL", "http://localhost:8002").rstrip("/")
    exec_body = {"kind": "agent", "target_id": "materials_chat_agent", "payload": payload, "user_id": user_id, "session_id": session_id}
    core_headers = service_to_core_identity_headers(
        tenant_id=str(tenant_id),
        actor_id=str(user_id),
        request_id=http_request.headers.get("X-AIPLAT-REQUEST-ID", f"req-{session_id}"),
    )
    try:
        async with _httpx.AsyncClient(timeout=300.0) as _client:
            _resp = await _client.post(
                f"{core_url}/api/core/gateway/execute",
                json=exec_body,
                headers=core_headers,
            )
            core_result = _resp.json()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"core_gateway_failed: {e}")
    if isinstance(core_result, dict):
        resp = dict(core_result)
        # Normalize nested output field
        if resp.get("output") and isinstance(resp["output"], dict):
            resp["answer"] = resp["output"].get("answer", "")
            resp["strategy"] = resp["output"].get("strategy", "")
        resp["ok"] = resp.get("ok", resp.get("status") == "completed")
    else:
        resp = {"ok": False, "status": "failed", "error": str(core_result)}
    resp["session_id"] = session_id
    resp["scope_applied"] = scope_applied
    try:
        from core.api.core_facade import note_external_resume

        sid = str(session_id)
        note_external_resume(
            sid,
            source="platform.conversations.query",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on platform.conversations.query",
            exc_info=True,
        )
    return resp


@router.post("/conversations/{session_id}/query/stream", response_model=StatusResponse)
async def query_conversation_stream(session_id: str, request: ConversationQueryRequest, http_request: Request, rt: RuntimeDep = None):
    """Stream conversation query response via Server-Sent Events.

    Args:
        session_id: 会话 ID。
        request: FastAPI Request。
        http_request: http_request 参数。
        rt: rt 参数。
    """
    from fastapi.responses import StreamingResponse
    import json as _json

    actor = actor_from_http(http_request, request.model_dump())
    tenant_id = str(actor.get("tenant_id") or DomainRouter.default_tenant())
    user_id = str(request.user_id or actor.get("actor_id") or "system")
    svc = _svc(rt)
    convo = await svc.get_conversation_session(session_id=session_id)
    scope_applied = normalize_conversation_scope(
        request.scope_override.model_dump(exclude_none=True) if request.scope_override else convo.get("scope") or {},
        fallback=convo.get("scope") or {},
    )
    doc_ids = [str(x).strip() for x in (scope_applied.get("doc_ids") or []) if str(x).strip()]
    wiki_titles = [str(x).strip() for x in (scope_applied.get("wiki_titles") or []) if str(x).strip()]
    collection_id = str(scope_applied.get("collection_id") or DomainRouter.default_collection())
    question = str(request.message or "").strip()

    # Domain routing (multi-domain support)
    domain_id = "default"
    domain_name = ""
    try:
        from core.api.core_facade import DomainRouter  # v2.5
        router = DomainRouter()
        domain_id = router.classify(question)
        domain_cfg = router.domain_config(domain_id)
        domain_name = domain_cfg.get("name", domain_id)
    except Exception as e:
        logging.warning(str(e), exc_info=True)

    await svc.append_conversation_user_message(
        tenant_id=tenant_id, session_id=session_id, user_id=user_id, content=question,
    )
    try:
        from core.api.core_facade import note_external_resume

        sid = str(session_id)
        note_external_resume(
            sid,
            source="platform.conversations.query.stream",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on platform.conversations.query.stream",
            exc_info=True,
        )

    # Retrieve content via unified retrieval (Wiki-first + CRAG fallback + domain routing)
    doc_content = ""
    try:
        from core.api.core_facade import sys_knowledge_retrieve  # v2.5
        retrieval_kwargs: dict = {
            "query": question, "top_k": 8, "wiki_first": True,
            "collection_id": collection_id, "tenant_id": tenant_id,
            "domain_id": domain_id,
        }
        if wiki_titles:
            retrieval_kwargs["wiki_titles"] = wiki_titles
        results = sys_knowledge_retrieve(**retrieval_kwargs)
        if results:
            doc_content = "\n\n---\n\n".join(
                f"[{r.get('title', '')}] {r.get('text', r.get('content', ''))}" 
                for r in results
            )
    except ImportError:
        pass  # noqa: optional-dependency

    async def _stream():
        if not doc_content:
            yield f"data: {_json.dumps({'error': 'no_document_content', 'done': True})}\n\n"
            return

        try:
            from core.api.core_facade import llm_generate_stream
            full_answer = []
            from core.api.core_facade import _sync_resolve  # v2.5
            system_prompt = _sync_resolve("kb-chat-system-role")
            async for chunk in llm_generate_stream(
                None,
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"知识内容：\n{doc_content[:8000]}\n\n用户问题：{question}\n\n请回答："},
                ],
                model_name=best_model_for_purpose("chat"), temperature=0.3,
                max_tokens=_best_max_tokens(best_model_for_purpose("chat")),
            ):
                if chunk:
                    full_answer.append(chunk)
                    yield f"data: {_json.dumps({'text': chunk})}\n\n"

            answer = "".join(full_answer).strip()
            # Save final answer to conversation
            try:
                from core.api.facades.service_facade import normalize_conversation_scope
                await svc.append_conversation_assistant_message(
                    tenant_id=tenant_id, session_id=session_id, user_id=user_id,
                    content=answer, citations=[], turn_summary=f"用户提问：{question}；本轮回答：{answer[:160]}",
                    strategy="stream_retrieve", mode="", intent="fact_lookup",
                    skills_used=["sys_kb_retrieve", "sys_llm_generate_stream"],
                    analysis={}, retrieval_policy={}, answer_strategy={}, run_id="",
                )
            except Exception as e:
                logging.warning(str(e), exc_info=True)
            yield f"data: {_json.dumps({'done': True, 'answer': answer, 'domain_id': domain_id, 'domain_name': domain_name})}\n\n"
        except Exception as e:
            yield f"data: {_json.dumps({'error': str(e), 'done': True})}\n\n"

    return StreamingResponse(_stream(), media_type="text/event-stream")


def _best_max_tokens(model_name: str = "") -> int:
    """Get optimal max_tokens based on model context window size."""
    try:
        from core.api.core_facade import get_model_max_completion  # v2.5
        return get_model_max_completion(model_name)
    except Exception:
        return 2000

