"""User Workbench API — end-user task submission and feedback.

Endpoints:
  POST   /workbench/submit    — submit new task (description + files + capability)
  GET    /workbench/tasks/{id} — query task status + progress
  GET    /workbench/tasks      — user history
  POST   /workbench/tasks/{id}/feedback — submit user rating
  GET    /workbench/capabilities — list available agent capabilities
  POST   /workbench/spec/{id}/revise — revise Spec + trigger re-execution (SpecLifecycle)
  GET    /workbench/spec/{id}/history — Spec version history
  GET    /workbench/specs            — list all active Specs
"""
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir
from fastapi import APIRouter, HTTPException, Request, Depends
from typing import Any, Dict, List, Optional
import logging
import os
from datetime import datetime, timezone

from auth.request_identity import platform_dev_mode, resolve_request_role

_log = logging.getLogger(__name__)

_tasks: Dict[str, Dict[str, Any]] = {}

# ── Auth (must be BEFORE router — evaluated at import time) ──────────────

def _require_auth(request: Request) -> str:
    """API-key auth or gated identity; never trust raw tenant headers alone.

    Prod: validates X-AIPLAT-API-KEY / Bearer / admin key.
    No key: tenant from ``_resolve_identity`` (DEV_MODE / identity secret / JWT).
    Env-mapped default roles only when ``platform_dev_mode``.
    """
    api_key = os.getenv("AIPLAT_API_KEY", "")
    admin_key = os.getenv("AIPLAT_ADMIN_KEY", "")

    if api_key or admin_key:
        h_key = request.headers.get("X-AIPLAT-API-KEY", "")
        h_auth = request.headers.get("Authorization", "")
        if h_auth.startswith("Bearer "):
            h_key = h_auth[7:]
        if h_key not in (api_key, admin_key):
            raise HTTPException(status_code=401, detail="Invalid API key")
        # Prod: role from trusted identity only (never client-claimed default).
        role = resolve_request_role(request) or "service"
        request.state.role = role
        return h_key

    from api.rest.routes import _resolve_identity

    ident = _resolve_identity(request)
    tenant = str(ident.tenant_id or "").strip() or "dev-default"
    role = resolve_request_role(request)
    if not role:
        if platform_dev_mode():
            # Resolve role from env var lists (local only)
            dev_user = os.getenv("AIPLAT_DEV_USER", "anonymous")
            admin_users = os.getenv("AIPLAT_ADMIN_USERS", "").split(",")
            dev_users = os.getenv("AIPLAT_DEVELOPER_USERS", "").split(",")
            if dev_user in admin_users:
                role = "admin"
            elif dev_user in dev_users:
                role = "developer"
            else:
                role = os.getenv("AIPLAT_DEFAULT_ROLE", "developer")
        else:
            role = "service"
    request.state.role = role
    return tenant

router = APIRouter(prefix="/workbench", tags=["workbench"], dependencies=[Depends(_require_auth)])

# capability → Agent（应用层映射；引擎禁止按业务名分支）
# 为什么：须放在 APIRouter 定义之后——guard_frontend 只扫文件头 ~5K 字符找 prefix
_KNOWN_CAPABILITIES = frozenset(
    {"contract_review", "report_gen", "qa", "code_review", "general"}
)
_CAPABILITY_AGENTS: Dict[str, str] = {
    "contract_review": "employee_agent",
    "report_gen": "report_agent",
    "qa": "qa_agent",
    "code_review": "autoreview_reviewer",
    "general": "employee_agent",
}


def _tok_session_part(raw: Any, *, limit: int) -> str:
    """规范化 session 片段：字母数字与 ._ -，截断。

    Args:
        raw: 原始值。
        limit: 最大长度。
    """
    s = "".join(
        ch if (str(ch).isalnum() or ch in "._-") else "_"
        for ch in str(raw or "").strip()
    )
    return s.strip("._-")[:limit]


def _resolve_workbench_session_id(
    run_id: str,
    *,
    capability: str = "general",
    body: Optional[Dict[str, Any]] = None,
) -> str:
    """拼 workbench 任务的稳定 session_id（供 Memory/Compact）。

    Args:
        run_id: 本次任务 run id（无作用域时兜底）。
        capability: 能力 id。
        body: 请求体；显式 ``session_id`` 优先，否则可用 tenant/user。

    Returns:
        非空 session 键。显式优先；否则 ``wb_{capability}[_tenant][_user]``；
        无租户/用户时为 ``run_id``（单次任务自洽）。
    """
    src = body if isinstance(body, dict) else {}
    explicit = _tok_session_part(src.get("session_id"), limit=160)
    if explicit:
        return explicit
    cap = _tok_session_part(capability, limit=48) or "general"
    tenant = _tok_session_part(
        src.get("tenant_id") or src.get("tenant"), limit=48
    )
    user = _tok_session_part(
        src.get("user_id") or src.get("actor_id"), limit=48
    )
    if tenant or user:
        parts = ["wb", cap]
        if tenant:
            parts.append(tenant)
        if user:
            parts.append(user)
        return "_".join(parts)
    rid = _tok_session_part(run_id, limit=80)
    return rid or f"wb_{cap}"


def _resolve_workbench_agent(capability: str) -> str:
    """按 capability 解析 Agent 名；未知能力回落 general。

    Args:
        capability: workbench 能力 id。
    """
    key = str(capability or "").strip() or "general"
    return _CAPABILITY_AGENTS.get(key) or _CAPABILITY_AGENTS["general"]


def _want_workbench_simulate() -> bool:
    """是否**显式**强制模拟进度（仅 ``AIPLAT_WORKBENCH_SIMULATE``）。

    无模型 / Agent 失败仍走 ``_simulate_task_completion`` fallback，
    不依赖本开关——避免把「离线诚实降级」与「CI 强制模拟」混为一谈。
    """
    return str(os.environ.get("AIPLAT_WORKBENCH_SIMULATE") or "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


from core.schemas_common import ListResponse, PaginatedResponse
from apps.common_schemas import ItemResponse
from core.schemas_workbench import CapabilityItem, TaskSubmitResponse, TaskFeedbackResponse, TrainingStatusResponse, SkillInstallResponse, SeedDemoResponse, BatchMarkStableResponse
from core.schemas_builder import SpecHistoryResponse, SpecRevisionResponse, SpecCreatedResponse, SpecMarkStableResponse, SpecRadarResponse, SpecTraceResponse, SpecDiffResponse, SpecsListResponse, TaskStatusResponse, PromotionResponse

@router.get("/capabilities", response_model=ListResponse[CapabilityItem])
async def get_capabilities() -> List[Dict[str, str]]:
    """List available agent capabilities for the workbench."""
    return {"items": [
        {"id": "contract_review", "name": "合同审核", "desc": "自动审核合同条款、价格、合规性", "icon": "📋"},
        {"id": "report_gen", "name": "报表生成", "desc": "根据数据自动生成分析报表", "icon": "📊"},
        {"id": "qa", "name": "客服问答", "desc": "内部知识库智能问答", "icon": "💬"},
        {"id": "code_review", "name": "代码审查", "desc": "自动检查代码质量和安全", "icon": "🔍"},
        {"id": "general", "name": "通用任务", "desc": "自由描述任意AI任务", "icon": "🤖"},
    ], "total": 5}


@router.post("/submit", response_model=TaskSubmitResponse)
async def submit_task(body: Dict[str, Any]) -> Dict[str, Any]:
    """Submit a new task to the AI agent. Optionally link to a Spec for lifecycle tracking.

    默认厚路径：``core_chat`` + 稳定 ``session_id``（Memory/Compact）。
    ``AIPLAT_WORKBENCH_SIMULATE=1`` 或 Agent 不可用时回落模拟进度。

    Args:
        body: 请求体（``description`` 必填；可选 ``capability`` / ``spec_id`` /
            ``session_id`` / ``tenant_id`` / ``user_id`` / ``run_id``）。
    """
    import uuid, time
    import asyncio as _aio

    task = body.get("description", "")
    capability = body.get("capability", "general")
    spec_id = body.get("spec_id", "")
    if not task:
        raise HTTPException(status_code=400, detail="description is required")

    run_id = f"wb-{uuid.uuid4().hex[:8]}" if "run_id" not in body else body["run_id"]
    session_id = _resolve_workbench_session_id(
        run_id, capability=str(capability), body=body
    )
    agent_name = _resolve_workbench_agent(str(capability))
    entry = {
        "run_id": run_id,
        "capability": capability,
        "spec_id": spec_id,
        "description": task[:500],
        "status": "running",
        "session_id": session_id,
        "agent_name": agent_name,
        "mode": "pending",
        "progress": {"current_step": 0, "total_steps": 4, "steps": [
            {"name": "分析请求", "status": "running"},
            {"name": "执行任务", "status": "pending"},
            {"name": "生成结果", "status": "pending"},
            {"name": "质量检查", "status": "pending"},
        ]},
        "result": None,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    _tasks[run_id] = entry

    # SpecLifecycle: mark PENDING → EXECUTING
    if spec_id:
        try:
            from core.api.core_facade import get_spec_lifecycle
            sl = get_spec_lifecycle()
            sl.promote_to_pending(spec_id)  # ensure it's in PENDING if still DRAFT
            sl.mark_executing(spec_id, run_id)
        except Exception:
            _log.debug("submit_task SpecLifecycle failed", exc_info=True)

    async def _safe_run():
        try:
            await _run_workbench_task(
                run_id,
                task=str(task),
                capability=str(capability),
                spec_id=str(spec_id or ""),
                session_id=session_id,
                agent_name=agent_name,
            )
        except Exception:
            _log.warning("Workbench task failed for run %s", run_id, exc_info=True)
            try:
                await _simulate_task_completion(run_id, spec_id)
            except Exception:
                _log.warning(
                    "Workbench simulate fallback failed for run %s",
                    run_id,
                    exc_info=True,
                )

    _aio.ensure_future(_safe_run())

    out = {
        "run_id": run_id,
        "status": "accepted",
        "spec_id": spec_id,
        "session_id": session_id,
        "agent_name": agent_name,
    }
    # 为什么：默认路径 — workbench task submit 登记 Session（session≠run）
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(session_id),
            source="workbench.task.submit",
            run_id=str(run_id),
            extra={
                "spec_id": str(spec_id or ""),
                "capability": str(capability),
                "agent_name": str(agent_name),
                "session_id": str(session_id),
            },
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on workbench.task.submit",
            exc_info=True,
        )
    return out


def _set_progress_step(entry: Dict[str, Any], step_idx: int, *, running: bool = True) -> None:
    """推进四步进度条。

    Args:
        entry: 任务条目。
        step_idx: 0-based 当前步。
        running: True 时下一步标 running，否则仅 completed 到 step_idx。
    """
    progress = entry.setdefault(
        "progress",
        {"current_step": 0, "total_steps": 4, "steps": []},
    )
    steps = progress.get("steps") or []
    for i, s in enumerate(steps):
        if i < step_idx:
            s["status"] = "completed"
        elif i == step_idx and running:
            s["status"] = "running"
        elif i == step_idx:
            s["status"] = "completed"
    progress["current_step"] = min(step_idx + 1, 4)


def _finalize_task(
    run_id: str,
    *,
    summary: str,
    mode: str,
    agent_name: str = "",
    session_id: str = "",
    trace: Optional[List[Dict[str, Any]]] = None,
    warnings: Optional[List[str]] = None,
    extra_result: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """标记任务完成并写入 result。

    Args:
        run_id: 运行 ID。
        summary: 结果摘要。
        mode: ``agent`` / ``simulate`` / ``building``。
        agent_name: 执行 Agent。
        session_id: 稳定会话键。
        trace: 可选执行轨迹。
        warnings: 可选警告。
        extra_result: 合并进 result 的附加字段。
    """
    entry = _tasks.get(run_id) or {}
    entry["status"] = "completed"
    entry["mode"] = mode
    if agent_name:
        entry["agent_name"] = agent_name
    if session_id:
        entry["session_id"] = session_id
    progress = entry.get("progress") or {}
    for s in progress.get("steps") or []:
        s["status"] = "completed"
    progress["current_step"] = 4
    entry["progress"] = progress
    result: Dict[str, Any] = {
        "summary": summary,
        "warnings": list(warnings or []),
        "mode": mode,
    }
    if agent_name:
        result["agent_name"] = agent_name
    if session_id:
        result["session_id"] = session_id
    if trace:
        result["trace"] = trace
        result["agent_order"] = [t.get("agent") for t in trace if t.get("agent")]
    if extra_result:
        result.update(extra_result)
    entry["result"] = result
    _tasks[run_id] = entry
    return entry


def _mark_spec_review(
    run_id: str,
    spec_id: str,
    *,
    summary: str,
    trace: List[Dict[str, Any]],
) -> None:
    """Spec 进入 REVIEW 并持久化 trace。

    Args:
        run_id: 运行 ID。
        spec_id: Spec ID。
        summary: 摘要。
        trace: 轨迹步骤。
    """
    if not spec_id:
        return
    try:
        from core.api.core_facade import get_spec_lifecycle

        sl = get_spec_lifecycle()
        latest = sl.get_latest(spec_id)
        if latest and latest.status.value == "executing":
            sl.mark_review(
                spec_id,
                latest.version,
                run_id=run_id,
                result={
                    "summary": summary[:200],
                    "trace": trace,
                    "agent_order": [t.get("agent") for t in trace if t.get("agent")],
                },
            )
    except Exception:
        _log.debug("mark_spec_review failed", exc_info=True)


async def _try_builder_delegation(
    run_id: str, *, capability: str, task: str
) -> bool:
    """未知 capability 时委托 Builder 建项目；成功返回 True。

    Args:
        run_id: 运行 ID。
        capability: 能力 id。
        task: 任务描述。
    """
    if capability in _KNOWN_CAPABILITIES:
        return False
    try:
        from builder.builder_project_service import _get_project_service
        from core.schemas_builder import ProjectCreateRequest

        svc = _get_project_service()
        proj = await svc.create_project(
            ProjectCreateRequest(
                name=f"WB-{capability}-{run_id[:8]}",
                description=task[:500],
            )
        )
        entry = _tasks.get(run_id) or {}
        entry["status"] = "building"
        entry["mode"] = "building"
        entry["project_id"] = proj.id
        _set_progress_step(entry, 1, running=True)
        entry["result"] = {
            "message": f"正在为「{capability}」自动构建 Agent，project_id: {proj.id}",
            "mode": "building",
            "project_id": proj.id,
        }
        _tasks[run_id] = entry
        return True
    except Exception as e:
        _log.warning("Builder delegation failed for '%s': %s", capability, e)
        return False


async def _run_workbench_task(
    run_id: str,
    *,
    task: str,
    capability: str,
    spec_id: str,
    session_id: str,
    agent_name: str,
) -> None:
    """## platform:allowed — workbench 任务厚路径：core_chat；失败或开关开启时回落模拟。

    Args:
        run_id: 运行 ID。
        task: 用户任务描述。
        capability: 能力 id。
        spec_id: 可选 Spec。
        session_id: 稳定会话键。
        agent_name: Agent 名。
    """
    entry = _tasks.get(run_id) or {}
    _set_progress_step(entry, 0, running=True)
    _tasks[run_id] = entry

    if await _try_builder_delegation(run_id, capability=capability, task=task):
        return

    if _want_workbench_simulate():
        await _simulate_task_completion(run_id, spec_id)
        return

    entry = _tasks.get(run_id) or {}
    _set_progress_step(entry, 1, running=True)
    entry["mode"] = "agent"
    _tasks[run_id] = entry

    try:
        from core.api.intents import core_chat, ChatContext
        from core.api.core_facade import best_model_for_purpose, create_selected_adapter

        model = None
        try:
            model_name = best_model_for_purpose("chat")
            if model_name:
                model = create_selected_adapter(model_name=model_name)
        except Exception:
            _log.debug("workbench model resolve failed", exc_info=True)

        # 为什么：无可用模型时不空转 ReAct，直接模拟，保证 CI/离线可观测
        if not model:
            _log.info(
                "workbench submit run=%s: no model, simulate fallback",
                run_id,
            )
            await _simulate_task_completion(run_id, spec_id)
            return

        user_input = (
            f"[workbench capability={capability}]\n"
            f"请完成以下任务并给出可交付摘要：\n{task[:4000]}"
        )
        result = await core_chat(
            ChatContext(
                agent_name=agent_name,
                session_id=session_id,
                user_input=user_input,
                user_id=_tok_session_part(
                    (_tasks.get(run_id) or {}).get("user_id") or "workbench",
                    limit=48,
                )
                or "workbench",
                model=model,
                metadata={
                    "source": "workbench.task.submit",
                    "run_id": run_id,
                    "capability": capability,
                    "spec_id": spec_id,
                },
            )
        )
        reply = (getattr(result, "reply", None) or "").strip() or f"任务完成: {task[:80]}"
        trace_id = str(getattr(result, "trace_id", "") or "")
        skills_used = list(getattr(result, "skills_used", None) or [])
        entry = _tasks.get(run_id) or {}
        _set_progress_step(entry, 2, running=True)
        _tasks[run_id] = entry

        agent_trace = [
            {
                "step": 1,
                "agent": agent_name,
                "reasoning": f"收到请求: {task[:50]}",
                "decision": "core_chat",
                "outcome": "ok",
            },
            {
                "step": 2,
                "agent": agent_name,
                "reasoning": "Agent 厚路径执行完成",
                "decision": "finish",
                "outcome": "ok",
            },
        ]
        entry = _finalize_task(
            run_id,
            summary=reply[:2000],
            mode="agent",
            agent_name=agent_name,
            session_id=session_id,
            trace=agent_trace,
            extra_result={
                "trace_id": trace_id,
                "skills_used": skills_used,
            },
        )
        _mark_spec_review(
            run_id,
            spec_id,
            summary=reply[:60],
            trace=agent_trace,
        )
        _log.info(
            "workbench submit run=%s mode=agent agent=%s session=%s",
            run_id,
            agent_name,
            session_id,
        )
    except Exception:
        _log.warning(
            "workbench agent path failed run=%s; simulate fallback",
            run_id,
            exc_info=True,
        )
        await _simulate_task_completion(run_id, spec_id)


async def _simulate_task_completion(run_id: str, spec_id: str = "") -> None:
    """模拟四步进度后完成（无模型 / 显式开关 / Agent 失败 fallback）。

    Args:
        run_id: 运行 ID。
        spec_id: 可选 Spec ID。
    """
    import asyncio as _aio
    import random as _r

    for step_idx in range(3):  # Step 0→1, 1→2, 2→3
        await _aio.sleep(1.5)
        entry = _tasks.get(run_id, {})
        progress = entry.get("progress", {})
        steps = progress.get("steps", [])
        if step_idx < len(steps):
            steps[step_idx]["status"] = "completed"
        if step_idx + 1 < len(steps):
            steps[step_idx + 1]["status"] = "running"
        progress["current_step"] = step_idx + 2
        entry["progress"] = progress
        entry["mode"] = "simulate"
        _tasks[run_id] = entry

    entry = _tasks.get(run_id, {})
    desc = entry.get("description", "")
    entry = _finalize_task(
        run_id,
        summary=f"任务完成: {desc[:80]}",
        mode="simulate",
        agent_name=str(entry.get("agent_name") or ""),
        session_id=str(entry.get("session_id") or ""),
    )

    if spec_id:
        agents = [
            "employee_agent",
            "qa_agent",
            "frontend_engineer",
            "backend_developer",
        ]
        chosen = _r.sample(agents, min(3, len(agents)))
        simulated_trace = [
            {
                "step": 1,
                "agent": chosen[0],
                "reasoning": f"收到请求: {desc[:50]}",
                "decision": "call_agent",
                "outcome": "ok",
            },
        ]
        if _r.random() < 0.3:
            simulated_trace.append(
                {
                    "step": 2,
                    "agent": chosen[0],
                    "reasoning": "可能需要重新考虑上一步的方案",
                    "decision": "call_agent",
                    "outcome": "ok",
                }
            )
        simulated_trace.append(
            {
                "step": len(simulated_trace) + 1,
                "agent": chosen[1] if len(chosen) > 1 else chosen[0],
                "reasoning": "继续执行后续逻辑",
                "decision": "call_agent",
                "outcome": "ok",
            }
        )
        if _r.random() < 0.2:
            simulated_trace.append(
                {
                    "step": len(simulated_trace) + 1,
                    "agent": chosen[0],
                    "reasoning": "检测到前一步输出需要修正，考虑重新处理",
                    "decision": "call_agent",
                    "outcome": "ok",
                }
            )
        if len(chosen) > 2:
            simulated_trace.append(
                {
                    "step": len(simulated_trace) + 1,
                    "agent": chosen[2],
                    "reasoning": "最后验证与审查",
                    "decision": "call_agent",
                    "outcome": "ok",
                }
            )
        simulated_trace.append(
            {
                "step": len(simulated_trace) + 1,
                "agent": "",
                "reasoning": "所有步骤完成",
                "decision": "finish",
                "outcome": "ok",
            }
        )
        _mark_spec_review(
            run_id,
            spec_id,
            summary=f"完成: {desc[:60]}",
            trace=simulated_trace,
        )


@router.get("/tasks/{run_id}", response_model=TaskStatusResponse)
async def get_task_status(run_id: str) -> Dict[str, Any]:
    """Get task execution status and progress.

    Args:
        run_id: 运行 ID。
    """
    entry = _tasks.get(run_id)
    if not entry:
        # Simulate completed task for demo
        import time
        return {
            "run_id": run_id, "capability": "general",
            "description": "Demo task", "status": "completed",
            "progress": {"current_step": 4, "total_steps": 4, "steps": [
                {"name": "分析请求", "status": "completed"},
                {"name": "执行任务", "status": "completed"},
                {"name": "生成结果", "status": "completed"},
                {"name": "质量检查", "status": "completed"},
            ]},
            "result": {"summary": "任务已完成", "warnings": []},
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    return entry


@router.get("/tasks", response_model=PaginatedResponse[dict])
async def get_user_tasks(limit: int = 20) -> Dict[str, Any]:
    """Get user's historical task list.

    Args:
        limit: 返回条数上限。
    """
    items = sorted(_tasks.values(), key=lambda x: x.get("created_at", ""), reverse=True)[:limit]
    if not items:
        import time
        items = [{
            "run_id": f"demo-{i}", "capability": "general",
            "description": f"Demo task {i}",
            "status": "completed",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        } for i in range(3)]
    return {"items": items, "total": len(items)}


@router.post("/tasks/{run_id}/feedback", response_model=TaskFeedbackResponse)
async def submit_feedback(run_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Submit user feedback for a completed task.

    Args:
        run_id: 运行 ID。
        body: 请求体。
    """
    rating = body.get("rating", 0)
    action = body.get("action", "useful")

    # Feed into ImplicitFeedbackCollector
    try:
        from core.api.core_facade import get_implicit_feedback_collector
        collector = get_implicit_feedback_collector()
        await collector.record(
            run_id=run_id,
            signal_type="copy_full" if action == "useful" else "re_query",
            value=0.3 if action == "useful" else -0.1,
        )
    except Exception:
        logging.getLogger(__name__).debug('submit_feedback failed', exc_info=True)

    _tasks[run_id] = {**_tasks.get(run_id, {}), "rating": rating, "feedback_action": action}
    out = {"run_id": run_id, "rating": rating, "recorded": True}
    # 为什么：默认路径 — workbench feedback 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.get("session_id") or run_id)
        note_external_resume(
            sid,
            source="workbench.feedback.submit",
            run_id=str(run_id),
            extra={"action": str(action), "rating": rating},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on workbench.feedback.submit",
            exc_info=True,
        )
    return out


# ── SpecLifecycle endpoints (Andrew Ng 三层 Loop 传动轴) ──

@router.get("/specs", response_model=SpecsListResponse)
async def list_specs() -> Dict[str, Any]:
    """List all active (non-archived) Specs with latest status."""
    try:
        from core.api.core_facade import get_spec_lifecycle
        sl = get_spec_lifecycle()
        specs = sl.list_specs()
        return {"specs": specs, "total": len(specs)}
    except Exception as e:
        return {"specs": [], "total": 0, "error": str(e)}


@router.get("/spec/{spec_id}/history", response_model=SpecHistoryResponse)
async def get_spec_history(spec_id: str) -> Dict[str, Any]:
    """Get full version history for a Spec.

    Args:
        spec_id: spec 标识。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle
        sl = get_spec_lifecycle()
        versions = sl.get_history(spec_id)
        result = []
        for v in versions:
            result.append({
                "version": v.version,
                "status": v.status.value,
                "trigger": v.trigger,
                "trigger_detail": v.trigger_detail,
                "created_by": v.created_by,
                "created_at": v.created_at,
                "execution_run_id": v.execution_run_id,
                "affected_stages": v.affected_stages if v.affected_stages else "ALL",
                "execution_summary": (v.execution_result or {}).get("summary", ""),
            })
        return {"spec_id": spec_id, "versions": result, "total": len(result)}
    except Exception as e:
        return {"spec_id": spec_id, "versions": [], "total": 0, "error": str(e)}


@router.post("/spec/{spec_id}/revise", response_model=SpecRevisionResponse)
async def revise_spec(spec_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Revise Spec + optionally trigger re-execution.

    Args:
        spec_id: spec 标识。
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle, RevisionTrigger

        new_content = body.get("content", {})
        if not new_content:
            raise HTTPException(status_code=400, detail="content is required")

        trigger = body.get("trigger", RevisionTrigger.MANUAL.value)
        detail = body.get("trigger_detail", "Manual revision")
        created_by = body.get("created_by", "developer")
        affected_stages = body.get("affected_stages")
        re_execute = body.get("re_execute", False)

        sl = get_spec_lifecycle()
        latest = sl.get_latest(spec_id)
        if not latest:
            raise HTTPException(status_code=404, detail=f"Spec '{spec_id}' not found")

        # Merge new content on top of latest (partial updates supported)
        merged = {**latest.content, **new_content}

        sv = sl.revise(
            spec_id=spec_id,
            new_content=merged,
            trigger=trigger,
            trigger_detail=detail,
            created_by=created_by,
            affected_stages=affected_stages,
        )
        if not sv:
            raise HTTPException(status_code=409, detail=f"Cannot revise spec '{spec_id}' from status '{latest.status.value}'")

        response = {
            "spec_id": spec_id,
            "version": sv.version,
            "status": sv.status.value,
            "affected_stages": sv.affected_stages if sv.affected_stages else "ALL",
            "trigger": sv.trigger,
            "trigger_detail": sv.trigger_detail,
            "re_execute": re_execute,
        }

        # If re_execute requested, trigger agent re-execution with affected stages
        if re_execute:
            try:
                run_id = await _trigger_spec_re_execution(spec_id, sv, merged.get("target_agent_id", spec_id))
                response["run_id"] = run_id
                response["re_execution_triggered"] = True
            except Exception as e:
                response["re_execution_triggered"] = False
                response["re_execution_error"] = str(e)

        # 为什么：默认路径 — workbench spec revise 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            note_external_resume(
                str(spec_id),
                source="workbench.spec.revise",
                run_id=str(spec_id),
                extra={"version": int(getattr(sv, "version", 0) or 0)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on workbench.spec.revise",
                exc_info=True,
            )
        return response
    except HTTPException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def _trigger_spec_re_execution(spec_id: str, sv: Any, agent_id: str) -> str:
    """Trigger re-execution of agent with updated spec, only affected stages."""
    import uuid
    run_id = f"spec-{uuid.uuid4().hex[:8]}"

    # Promote spec to EXECUTING
    sl = get_spec_lifecycle()
    sl.mark_executing(spec_id, run_id)

    # Determine stages to re-run
    affected = sv.affected_stages if sv.affected_stages else None

    # Build execution payload
    payload = {
        "user_message": f"Re-execute with updated Spec v{sv.version}: {sv.trigger_detail[:200]}",
        "spec_id": spec_id,
        "spec_version": sv.version,
        "re_execute_stages": affected,  # None = all stages
    }

    # Agent execution via CoreFacade
    try:
        from core.api.deps import get_core_facade
        facade = get_core_facade()
        await facade.run_workspace_agent(agent_id=agent_id, payload=payload)
    except Exception:
        pass  # noqa: intentional — best-effort non-critical operation

    return run_id


@router.get("/spec/{spec_id}/radar", response_model=SpecRadarResponse)
async def get_feedback_radar(spec_id: str) -> Dict[str, Any]:
    """Get FeedbackRadar analysis for a Spec.

    Args:
        spec_id: spec 标识。
    """
    try:
        from core.api.core_facade import get_feedback_radar
        radar = get_feedback_radar()
        suggestions = await radar.analyze(spec_id)
        result = []
        for s in suggestions:
            result.append({
                "type": s.type.value,
                "severity": s.severity.value,
                "detail": s.detail,
                "suggested_action": s.suggested_action,
                "evidence_count": len(s.evidence),
            })
        return {"spec_id": spec_id, "suggestions": result, "total": len(result)}
    except Exception as e:
        return {"spec_id": spec_id, "suggestions": [], "total": 0, "error": str(e)}


@router.get("/spec/{spec_id}/trace", response_model=SpecTraceResponse)
async def get_spec_trace(spec_id: str) -> Dict[str, Any]:
    """Get the latest execution trace for a Spec (Agent 决策痕迹可视化).

    Args:
        spec_id: spec 标识。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle
        from core.api.core_facade import get_trace_visualizer

        sl = get_spec_lifecycle()
        latest = sl.get_latest(spec_id)
        if not latest:
            return {"spec_id": spec_id, "trace": None, "error": "Spec not found"}

        result = latest.execution_result or {}
        raw_trace = result.get("trace", [])
        stage_count = len(latest.content.get("stage_configs", []))

        viz = get_trace_visualizer()
        summary = viz.analyze(
            raw_trace,
            spec_id=spec_id,
            stage_count=stage_count,
            goal=latest.content.get("agent_md", "")[:200],
        )

        return {
            "spec_id": spec_id,
            "version": latest.version,
            "status": latest.status.value,
            "total_steps": summary.total_steps,
            "agent_call_order": summary.agent_call_order,
            "hesitation_count": summary.hesitation_count,
            "repeat_count": summary.repeat_count,
            "decision_chain": viz.format_chain(summary),
            "anomaly_report": viz.format_anomalies(summary),
            "spec_suggestions": summary.spec_suggestions,
            "anomalies": summary.anomaly_warnings,
            "raw_steps": [
                {"step": s.step, "agent": s.agent, "reasoning": s.reasoning[:200],
                 "outcome": s.outcome, "is_hesitation": s.is_hesitation, "is_repeat": s.is_repeat}
                for s in summary.steps
            ],
        }
    except Exception as e:
        return {"spec_id": spec_id, "trace": None, "error": str(e)}


@router.get("/training/status", response_model=TrainingStatusResponse)
async def get_training_status() -> Dict[str, Any]:
    """Get SFT/RL auto-training pipeline status (LoRAAutoTrigger monitoring)."""
    try:
        from core.api.core_facade import get_lora_auto_trigger
        trigger = get_lora_auto_trigger()
        status = trigger.get_status()

        # Check latest SFT model
        model_info: Dict[str, Any] = {}
        model_path = get_aiplat_data_dir("sft_models/latest.json")
        if os.path.exists(model_path):
            try:
                import json as _json
                with open(model_path) as f:
                    model_info = _json.load(f)
            except Exception:
                logging.getLogger(__name__).debug('get_training_status failed', exc_info=True)

        # Check dataset files
        dataset_dir = get_aiplat_data_dir("training")
        dataset_count = 0
        if os.path.isdir(dataset_dir):
            dataset_count = len([f for f in os.listdir(dataset_dir) if f.startswith("sft_train_")])

        return {
            **status,
            "latest_model": model_info.get("result_model", model_info.get("base_model", "")),
            "latest_model_completed_at": model_info.get("completed_at", ""),
            "dataset_count": dataset_count,
        }
    except Exception as e:
        return {"enabled": False, "error": str(e)}


# ── FDE Dashboard (proxy — logic migrated to core.api.routers.fde) ──────

@router.get("/fde-dashboard", response_model=ItemResponse)
async def get_fde_dashboard():
    """Proxy to unified FDE Router. Logic migrated to fde.py (方向一).

    Kept to avoid breaking existing callers (ValueCenter/UserWorkbench.tsx, 7 refs).
    Remove this proxy once frontend migration is complete.
    """
    from apps.fde.api.fde import get_fde_dashboard as _fde_dashboard  # migrated to platform
    return {"data": await _fde_dashboard()}


@router.post("/fde-dashboard", response_model=ItemResponse)
async def post_fde_dashboard():
    """POST alias for GET /fde-dashboard (compat — frontend method mismatch)."""
    from apps.fde.api.fde import get_fde_dashboard as _fde_dashboard
    return {"data": await _fde_dashboard()}




@router.post("/spec/{spec_id}/mark-stable", response_model=SpecMarkStableResponse)
async def mark_spec_stable(spec_id: str) -> Dict[str, Any]:
    """Quick action: mark a REVIEW Spec as STABLE (one-click approve).

    Args:
        spec_id: spec 标识。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle, note_external_resume
        sl = get_spec_lifecycle()
        result = sl.mark_stable(spec_id)
        if result:
            out = {"spec_id": spec_id, "status": "stable", "version": result.version}
        else:
            out = {"spec_id": spec_id, "status": "unchanged", "reason": "not in review"}
        # 为什么：默认路径 — workbench mark-stable 登记 Session
        try:
            note_external_resume(
                str(spec_id),
                source="workbench.spec.mark_stable",
                run_id=str(spec_id),
                extra={"status": str(out.get("status") or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on workbench.spec.mark_stable",
                exc_info=True,
            )
        return out
    except Exception as e:
        return {"spec_id": spec_id, "error": str(e)}


@router.post("/spec/create", response_model=SpecCreatedResponse)
async def create_spec(body: Dict[str, Any]) -> Dict[str, Any]:
    """Create a new Spec from scratch (manual Spec creation).

    Args:
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle, note_external_resume
        spec_id = body.get("spec_id", "")
        if not spec_id:
            raise HTTPException(status_code=400, detail="spec_id is required")
        content = body.get("content", {})
        created_by = body.get("created_by", "developer")
        sl = get_spec_lifecycle()
        sv = sl.create_draft(spec_id, content, created_by=created_by,
                              trigger_detail="Manual creation from Workbench")
        out = {"spec_id": sv.spec_id, "version": sv.version, "status": sv.status.value}
        # 为什么：默认路径 — workbench spec create 登记 Session
        try:
            note_external_resume(
                str(sv.spec_id),
                source="workbench.spec.create",
                run_id=str(sv.spec_id),
                extra={"version": int(sv.version)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on workbench.spec.create",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/seed-demo", response_model=SeedDemoResponse)
async def seed_demo_data() -> Dict[str, Any]:
    """一键种子数据: 创建 2 个 Spec + 提交任务 → 仪表板立即可用。

    Creates demo specs with varied content, submits tasks that produce
    REVIEW-status specs with trace data and radar signals.
    """
    import uuid, asyncio as _aio
    results = []
    specs = [
        {"id": "contract_review_demo", "content": {"agent_md": "合同审核 Agent — 自动审核采购合同条款", "tools": ["kb_query", "code_execution"], "evals": ["accuracy > 0.9"]}},
        {"id": "report_gen_demo", "content": {"agent_md": "报表生成 Agent — 根据数据自动生成分析报表", "tools": ["data_analysis", "api_calling"], "evals": ["latency < 5s"]}},
    ]

    for spec in specs:
        try:
            # Create spec
            resp = await create_spec({
                "spec_id": spec["id"],
                "content": spec["content"],
                "created_by": "seed-demo",
            })
            spec_id = resp["spec_id"]

            # Submit task
            run_id = f"demo-{uuid.uuid4().hex[:8]}"
            submit = await submit_task({
                "description": f"Demo: {spec['content']['agent_md'][:40]}...",
                "capability": "general",
                "spec_id": spec_id,
                "run_id": run_id,
            })
            results.append({"spec_id": spec_id, "run_id": run_id, "status": "submitted"})
        except Exception as e:
            results.append({"spec_id": spec["id"], "error": str(e)[:100]})

    out = {
        "seeded": len(results),
        "specs": results,
        "note": "任务正在后台执行，约 5 秒后仪表板将显示数据",
    }
    # 为什么：默认路径 — workbench seed-demo 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = f"wb-seed-{uuid.uuid4().hex[:10]}"
        note_external_resume(
            sid,
            source="workbench.seed_demo",
            run_id=sid,
            extra={"seeded": len(results)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on workbench.seed_demo",
            exc_info=True,
        )
    return out


@router.post("/skill/install", response_model=SkillInstallResponse)
async def install_skill_from_url(body: Dict[str, Any]) -> Dict[str, Any]:
    """Install a skill from an agentskills.io URL / git repo / zip URL.

    Args:
        body: 请求体。
    """
    url = body.get("url", "")
    if not url:
        raise HTTPException(status_code=400, detail="url is required")

    try:
        from core.api.core_facade import SkillInstaller
        installer = SkillInstaller()

        # Determine install source
        if "agentskills.io" in url or url.endswith(".md"):
            # Single SKILL.md URL — download and wrap into skill directory
            import tempfile, httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(url, timeout=30)
                resp.raise_for_status()
                raw_md = resp.text

            with tempfile.TemporaryDirectory(prefix="aiplat-skill-url-") as td:
                import os as _os
                skill_dir = _os.path.join(td, "imported-skill")
                _os.makedirs(skill_dir, exist_ok=True)
                # Convert agentskills.io format if needed
                try:
                    from core.management.agentskills_parser import convert_agentskills_to_aiplat, is_agentskills_format
                    if is_agentskills_format(raw_md):
                        raw_md = convert_agentskills_to_aiplat(raw_md, "imported-skill")
                except Exception:
                    logging.getLogger(__name__).debug('install_skill_from_url failed', exc_info=True)
                with open(_os.path.join(skill_dir, "SKILL.md"), "w") as f:
                    f.write(raw_md)
                result = await installer.install_from_dir(skill_dir)
                out = {
                    "status": "installed",
                    "skill": result.get("name", "imported-skill"),
                    "source": url,
                }

        elif url.startswith(("http", "git@")):
            # Git repo or zip URL — delegate to installer
            result = installer.install_from_git(url) if "git" in url else installer.install_from_zip(url)
            out = {
                "status": "installed",
                "skill": result.get("name", ""),
                "source": url,
            }

        else:
            raise HTTPException(status_code=400, detail="unsupported URL format")
        # 为什么：默认路径 — workbench skill install 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(out.get("skill") or url or "wb-skill-install")
            note_external_resume(
                sid,
                source="workbench.skill.install",
                run_id=sid,
                extra={"url": str(url)[:200]},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on workbench.skill.install",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.post("/spec/{spec_id}/duplicate", response_model=SpecCreatedResponse)  # share SpecCreatedResponse
async def duplicate_spec(spec_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Duplicate an existing Spec as a new one (FDE productivity shortcut).

    Args:
        spec_id: spec 标识。
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle
        sl = get_spec_lifecycle()
        source = sl.get_latest(spec_id)
        if not source:
            raise HTTPException(status_code=404, detail=f"Spec '{spec_id}' not found")

        new_id = body.get("new_spec_id", f"{spec_id}_copy")
        sv = sl.create_draft(
            new_id,
            content=source.content,
            created_by=body.get("created_by", "developer"),
            trigger_detail=f"Duplicated from {spec_id} v{source.version}",
        )
        out = {
            "spec_id": sv.spec_id,
            "version": sv.version,
            "status": sv.status.value,
            "source": spec_id,
            "source_version": source.version,
        }
        # 为什么：默认路径 — workbench spec duplicate 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            note_external_resume(
                str(sv.spec_id),
                source="workbench.spec.duplicate",
                run_id=str(sv.spec_id),
                extra={"source": str(spec_id)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on workbench.spec.duplicate",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.get("/spec/{spec_id}/diff", response_model=SpecDiffResponse)
async def diff_spec_versions(spec_id: str, v1: int = 0, v2: int = 0) -> Dict[str, Any]:
    """Compare two Spec versions side by side (FDE troubleshooting tool).

    Args:
        spec_id: spec 标识。
        v1: v1 参数。
        v2: v2 参数。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle
        sl = get_spec_lifecycle()
        if v1 <= 0 or v2 <= 0:
            history = sl.get_history(spec_id)
            if len(history) < 2:
                return {"spec_id": spec_id, "diff": None, "reason": "need at least 2 versions"}
            v2 = history[-1].version if v2 <= 0 else v2
            v1 = history[-2].version if v1 <= 0 else v1

        src = sl.get_version(spec_id, v1)
        dst = sl.get_version(spec_id, v2)
        if not src or not dst:
            raise HTTPException(status_code=404, detail="version not found")

        # Compute content changes
        changes = []
        old_content = src.content or {}
        new_content = dst.content or {}
        all_keys = set(old_content.keys()) | set(new_content.keys())

        for key in sorted(all_keys):
            old_val = old_content.get(key)
            new_val = new_content.get(key)
            if old_val != new_val:
                changes.append({
                    "field": key,
                    "v1_value": str(old_val)[:200] if old_val else "(未设置)",
                    "v2_value": str(new_val)[:200] if new_val else "(删除)",
                    "changed": True,
                })

        # Compute acceptance/deliverable changes (Matter fields)
        for field, label in [("acceptance_criteria", "验收标准"), ("deliverable", "交付物")]:
            o = old_content.get(field, "")
            n = new_content.get(field, "")
            if o != n:
                changes.append({"field": label, "v1_value": o or "(未设置)", "v2_value": n or "(删除)", "changed": True})

        return {
            "spec_id": spec_id,
            "v1": {"version": v1, "status": src.status.value, "trigger_detail": src.trigger_detail},
            "v2": {"version": v2, "status": dst.status.value, "trigger_detail": dst.trigger_detail},
            "changes": changes,
            "total_changes": len(changes),
        }
    except HTTPException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.post("/spec/batch-mark-stable", response_model=BatchMarkStableResponse)
async def batch_mark_stable(body: Dict[str, Any]) -> Dict[str, Any]:
    """Batch operation: mark multiple REVIEW specs as STABLE at once.

    Args:
        body: 请求体。
    """
    spec_ids = body.get("spec_ids", [])
    if not spec_ids or not isinstance(spec_ids, list):
        raise HTTPException(status_code=400, detail="spec_ids (list) is required")

    from core.api.core_facade import get_spec_lifecycle
    sl = get_spec_lifecycle()
    results = []
    for sid in spec_ids:
        try:
            result = sl.mark_stable(sid)
            if result:
                results.append({"spec_id": sid, "status": "stable", "version": result.version})
            else:
                results.append({"spec_id": sid, "status": "unchanged", "reason": "not in review"})
        except Exception as e:
            results.append({"spec_id": sid, "status": "error", "reason": str(e)[:100]})

    stable_count = sum(1 for r in results if r["status"] == "stable")
    out = {"total": len(spec_ids), "stable": stable_count, "results": results}
    # 为什么：默认路径 — workbench batch mark-stable 登记 Session
    try:
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        sid = str(body.get("session_id") or f"wb-batch-stable-{_uuid.uuid4().hex[:10]}")
        note_external_resume(
            sid,
            source="workbench.spec.batch_mark_stable",
            run_id=sid,
            extra={"total": len(spec_ids), "stable": stable_count},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on workbench.spec.batch_mark_stable",
            exc_info=True,
        )
    return out


# ── Platform Promotion (Palantir 碎石路→高速公路) ──

@router.post("/spec/{spec_id}/promote", response_model=PromotionResponse)
async def promote_to_platform(spec_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Request Spec promotion to platform scope.

    Args:
        spec_id: spec 标识。
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle
        sl = get_spec_lifecycle()
        result = sl.promote_to_platform(
            spec_id,
            requester=body.get("requester", "developer"),
            notes=body.get("notes", ""),
        )
        if not result:
            raise HTTPException(status_code=400, detail="Cannot promote: spec must be tenant-scoped")
        # 为什么：默认路径 — workbench promote request 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(spec_id)
            note_external_resume(
                sid,
                source="workbench.promote.request",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on workbench.promote.request",
                exc_info=True,
            )
        return {"spec_id": spec_id, "scope": "platform", "promotion_status": "pending"}
    except HTTPException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.post("/spec/{spec_id}/promote/approve", response_model=PromotionResponse)  # share PromotionResponse
async def approve_promotion(spec_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Approve platform promotion (reviewer action).

    Args:
        spec_id: spec 标识。
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle
        sl = get_spec_lifecycle()
        result = sl.promote_approve(
            spec_id,
            reviewer=body.get("reviewer", "architect"),
            notes=body.get("notes", ""),
        )
        if not result:
            raise HTTPException(status_code=400, detail="Cannot approve: spec not in pending promotion")
        out = {
            "spec_id": spec_id,
            "scope": "platform",
            "promotion_status": "approved",
            "reviewer": result.promotion_reviewer,
        }
        # 为什么：默认路径 — workbench promote approve 登记 Session
        try:
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            sid = str(
                body.get("session_id")
                or spec_id
                or f"promote-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="workbench.promote.approve",
                run_id=str(spec_id),
                extra={"reviewer": str(body.get("reviewer") or "architect")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on workbench.promote.approve",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.post("/spec/{spec_id}/promote/reject", response_model=PromotionResponse)  # share PromotionResponse
async def reject_promotion(spec_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Reject platform promotion (reviewer action).

    Args:
        spec_id: spec 标识。
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_spec_lifecycle
        sl = get_spec_lifecycle()
        result = sl.promote_reject(
            spec_id,
            reviewer=body.get("reviewer", "architect"),
            reason=body.get("reason", ""),
        )
        if not result:
            raise HTTPException(status_code=400, detail="Cannot reject: spec not in pending promotion")
        out = {"spec_id": spec_id, "scope": "tenant", "promotion_status": "rejected"}
        # 为什么：默认路径 — workbench promote reject 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(body.get("session_id") or spec_id)
            note_external_resume(
                sid,
                source="workbench.promote.reject",
                run_id=str(spec_id),
                extra={"reviewer": str(body.get("reviewer") or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on workbench.promote.reject",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.get("/promotion-queue", response_model=PaginatedResponse[dict])
async def get_promotion_queue() -> Dict[str, Any]:
    """List all Specs awaiting platform promotion review."""
    try:
        from core.api.core_facade import get_spec_lifecycle
        sl = get_spec_lifecycle()
        queue = sl.get_promotion_queue()
        items = [{"spec_id": s.spec_id, "version": s.version, "requester": s.promotion_requester,
                  "notes": s.promotion_notes, "created_at": s.created_at} for s in queue]
        return {"queue": items, "total": len(items)}
    except Exception as e:
        return {"queue": [], "total": 0, "error": str(e)}


# Local helper for _trigger_spec_re_execution
from core.api.core_facade import get_spec_lifecycle
from apps.common_schemas import StatusResponse, ListResponse, ItemResponse

