"""
aiPlat Intents — the UNIFIED intent-level API for all AI interactions.

Design principle:
  Application declares intent. Core automatically activates all
  relevant subsystems (Memory, Trace, Skills, Evaluation, ...).
  Application NEVER needs to know which subsystems exist.

Three intents cover all AI application needs:
  core_chat(...)    — agent conversation (PM, support, QA, ...)
  core_execute(...) — pipeline execution (build, test, deploy, ...)
  core_query(...)   — knowledge retrieval (search, RAG, ...)

All three are application-agnostic: they know HOW to run AI,
not WHAT the business context is. Applications interpret results
at their layer (PRD ready detection, approval logic, etc.).
"""

from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import logging
from typing import Any, Dict, List, Optional

from core.api.core_facade import get_default_model  # P0-A2: 经 CoreFacade


# ═══════════════════════════════════════════════════════════════
# Data types
# ═══════════════════════════════════════════════════════════════

class ChatContext:
    """Intent-level chat input. Application declares WHO to chat with
    and WHAT to say. Core activates Memory/Trace/Skills automatically."""

    def __init__(
        self,
        *,
        agent_name: str,
        session_id: str,
        user_input: str,
        user_id: str = "system",
        model: Any = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """初始化。

        Args:
            agent_name: agent_name 参数。
            session_id: 会话 ID。
            user_input: user_input 参数。
            user_id: 用户 ID。
            model: 模型名。
            metadata: metadata 参数。
        """
        self.agent_name = agent_name
        self.session_id = session_id
        self.user_input = user_input
        self.user_id = user_id
        self.model = model
        self.metadata = metadata or {}


class ChatResult:
    """Structured chat output. Application interprets the reply
    at its layer (PRD ready, approval needed, etc.)."""

    def __init__(
        self,
        *,
        reply: str,
        trace_id: str = "",
        skills_used: Optional[List[str]] = None,
        memory_saved: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """初始化。

        Args:
            reply: reply 参数。
            trace_id: trace 标识。
            skills_used: skills_used 参数。
            memory_saved: memory_saved 参数。
            metadata: metadata 参数。
        """
        self.reply = reply
        self.trace_id = trace_id
        self.skills_used = skills_used or []
        self.memory_saved = memory_saved
        self.metadata = metadata or {}


class ExecuteContext:
    """Intent-level pipeline execution input. Application declares
    WHAT to run. Core activates Evaluation/Trace/Feedback automatically."""

    def __init__(
        self,
        *,
        stages: List[Any],
        input_data: Dict[str, Any] = None,
        model: Any = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """初始化。

        Args:
            stages: stages 参数。
            input_data: input_data 参数。
            model: 模型名。
            metadata: metadata 参数。
        """
        self.stages = stages
        self.input_data = input_data or {}
        self.model = model
        self.metadata = metadata or {}


class ExecuteResult:
    """Structured pipeline execution output."""

    def __init__(
        self,
        *,
        success: bool,
        output: Dict[str, Any] = None,
        trace_id: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """初始化。

        Args:
            success: success 参数。
            output: output 参数。
            trace_id: trace 标识。
            metadata: metadata 参数。
        """
        self.success = success
        self.output = output or {}
        self.trace_id = trace_id
        self.metadata = metadata or {}


class QueryContext:
    """Intent-level knowledge query input."""

    def __init__(
        self,
        *,
        query_text: str,
        session_id: str = "",
        scope: Optional[Dict[str, Any]] = None,
        model: Any = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """初始化。

        Args:
            query_text: query_text 参数。
            session_id: 会话 ID。
            scope: scope 参数。
            model: 模型名。
            metadata: metadata 参数。
        """
        self.query_text = query_text
        self.session_id = session_id
        self.scope = scope or {}
        self.model = model
        self.metadata = metadata or {}


class QueryResult:
    """Structured knowledge query output."""

    def __init__(
        self,
        *,
        answer: str,
        citations: Optional[List[Dict[str, Any]]] = None,
        trace_id: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """初始化。

        Args:
            answer: answer 参数。
            citations: citations 参数。
            trace_id: trace 标识。
            metadata: metadata 参数。
        """
        self.answer = answer
        self.citations = citations or []
        self.trace_id = trace_id
        self.metadata = metadata or {}


# ═══════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════

def _unwrap_agent_reply(reply: str) -> str:
    """Extract human-readable text from agent output formats.
    
    Handles: {"type":"done","answer":"..."}  → "..." 
             {"type":"chitchat","response":"..."}  → "..."
    """
    if not reply or not isinstance(reply, str):
        return reply or ""
    s = reply.strip()
    if s.startswith("{") and s.endswith("}"):
        try:
            import json
            d = json.loads(s)
            if isinstance(d, dict):
                if d.get("type") == "done" and d.get("answer"):
                    return str(d["answer"])
                if d.get("type") == "chitchat" and d.get("response"):
                    return str(d["response"])
                if d.get("answer"):
                    return str(d["answer"])
        except (json.JSONDecodeError, ValueError):  # noqa: best-effort-parse
            pass
    return reply


# ═══════════════════════════════════════════════════════════════
# Intent implementations — application-agnostic, auto-activate subsystems
# ═══════════════════════════════════════════════════════════════


def resolve_core_chat_loop_binding(
    agent_type: str,
    frontmatter: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """解析 core_chat 是否离开 conversational 快路径。

    Args:
        agent_type: AGENT.md ``agent_type``。
        frontmatter: Agent frontmatter（含 required_skills/tools、architecture_profile）。

    Returns:
        ``create_agent_type`` / ``skills`` / ``tools`` / ``promoted``。
        纯对话（无工具/技能/厚 profile）保持 conversational + 空绑定。
    """
    fm = frontmatter if isinstance(frontmatter, dict) else {}
    create_type = str(agent_type or "conversational").strip() or "conversational"
    skills = [
        s for s in list(fm.get("required_skills") or [])
        if isinstance(s, str) and s.strip()
    ]
    tools = [
        t for t in list(fm.get("required_tools") or [])
        if isinstance(t, str) and t.strip()
    ]
    ap = str(fm.get("architecture_profile") or "").strip().lower()
    thick_ap = ap in ("react_tools", "plan_execute", "reflect_loop")
    needs_loop = bool(tools) or bool(skills) or thick_ap
    promoted = False
    if create_type == "conversational" and needs_loop:
        create_type = "react"
        promoted = True
    if create_type == "conversational" and not needs_loop:
        skills = []
        tools = []
    return {
        "create_agent_type": create_type,
        "skills": skills,
        "tools": tools,
        "promoted": promoted,
        "architecture_profile": ap,
    }


async def core_chat(ctx: ChatContext) -> ChatResult:
    """Execute a conversational agent turn.

    Args:
        ctx: ctx 参数。
    """
    import time
    import uuid as _uuid

    from core.api.core_facade import (
        create_agent, get_agent_frontmatter, get_default_model,
    )
    from core.api.facades.skill_tool_facade import get_skill_registry

    trace_id = f"chat_{_uuid.uuid4().hex[:12]}"

    # ── 1. AgentRegistry: discover agent config ──
    system_prompt = ""
    agent_type = "conversational"
    frontmatter: Dict[str, Any] = {}
    try:
        frontmatter = get_agent_frontmatter(ctx.agent_name) or {}
        if frontmatter:
            system_prompt = frontmatter.get("_sop_body", "") or frontmatter.get("system_prompt", "")
            agent_type = frontmatter.get("agent_type", agent_type)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Try PromptLoader for templated system prompt (versioned, managed)
    if not system_prompt or len(system_prompt) < 50:
        try:
            from core.api.core_facade import _async_prompt_resolve  # P0-A2: 经 CoreFacade
            _tmpl_id = f"agent-{ctx.agent_name}"
            _tmpl = await _async_prompt_resolve(_tmpl_id, agent_name=ctx.agent_name)
            if _tmpl and len(_tmpl) > len(system_prompt):
                system_prompt = _tmpl
                logging.getLogger("core.intents").debug(
                    "Using PromptLoader template '%s' for agent '%s'", _tmpl_id, ctx.agent_name)
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

    if not system_prompt:
        try:
            import os as _os
            import yaml as _yaml
            seeds = _os.getenv("AIPLAT_WORKSPACE_SEEDS",
                _os.path.join(_os.getenv("AIPLAT_HOME", get_aiplat_home()), "workspace_seeds"))
            md_path = _os.path.join(seeds, "agents", ctx.agent_name, "AGENT.md")
            if not _os.path.exists(md_path):
                md_path = _os.path.join(get_aiplat_home(), "agents", ctx.agent_name, "AGENT.md")
            if _os.path.exists(md_path):
                with open(md_path, "r") as f:
                    raw = f.read()
                if raw.startswith("---"):
                    parts = raw.split("---", 2)
                    if len(parts) >= 3:
                        fm = _yaml.safe_load(parts[1]) or {}
                        system_prompt = parts[2].strip()
                        agent_type = fm.get("agent_type", agent_type)
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    if not system_prompt:
        logging.getLogger("core.intents").warning(
            "AGENT.md not found or empty for agent '%s'. Using bare-minimum fallback prompt. "
            "Agent behavior will be unpredictable. "
            "Create AGENT.md at ~/.aiplat/agents/%s/AGENT.md with SOP instructions.",
            ctx.agent_name, ctx.agent_name,
        )
        from core.api.core_facade import _async_prompt_resolve  # P0-A2: 经 CoreFacade
        system_prompt = await _async_prompt_resolve("agent-fallback", agent_name=str(ctx.agent_name))

    # ── 2. MemoryManager: load conversation history + full context ──
    memory_saved = False
    message_history: List[Dict[str, str]] = [{"role": "user", "content": ctx.user_input}]
    try:
        from core.api.core_facade import get_memory_manager as _get_mem  # P0-A2: 经 CoreFacade
        mgr = _get_mem()
        mem_ctx = await mgr.build_context(
            current_query=ctx.user_input,
            system_prompt=system_prompt,
            session_id=ctx.session_id,
        )
        if mem_ctx:
            # ── Messages: Working memory history ──
            existing = mem_ctx.messages if hasattr(mem_ctx, 'messages') else (
                mem_ctx.get("messages") if isinstance(mem_ctx, dict) else None)
            if existing is None:
                existing = mem_ctx.get("history") if isinstance(mem_ctx, dict) else []
            if isinstance(existing, list):
                message_history = list(existing) + message_history

            # ── Episodic summary: prepend to system prompt ──
            episodic = getattr(mem_ctx, 'episodic_summary', '') or ''
            if episodic and len(episodic) > 10:
                system_prompt = (
                    f"## 历史会话摘要\n{episodic[:1500]}\n\n---\n\n{system_prompt}"
                )

            # ── Semantic memories: inject as context ──
            relevant = getattr(mem_ctx, 'relevant_memories', '') or ''
            if isinstance(relevant, str) and len(relevant) > 10:
                message_history.insert(0, {
                    "role": "system",
                    "content": f"## 相关历史知识\n{str(relevant)[:2000]}"
                })
            elif isinstance(relevant, list) and relevant:
                parts = []
                for m in relevant[:3]:
                    if isinstance(m, dict):
                        parts.append(str(m.get('content', ''))[:300])
                    else:
                        parts.append(str(m)[:300])
                if parts:
                    message_history.insert(0, {
                        "role": "system",
                        "content": "## 相关历史知识\n" + "\n---\n".join(parts)
                    })

            # ── Token budget check ──
            tc = getattr(mem_ctx, 'token_count', 0)
            if tc > 30000:
                logging.getLogger("core.intents").warning(
                    "Context token count high: %d (session=%s)", tc, ctx.session_id)

            # ── System reminder ──
            reminder = getattr(mem_ctx, 'reminder', None)
            if reminder:
                message_history.insert(0, {
                    "role": "user",
                    "content": f"[系统提醒] {str(reminder)[:500]}"
                })
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # ── 3. SkillRegistry: bind matching Skills / Tools ──
    # Pure conversational (no required_tools/skills) keeps direct-LLM fast path.
    # Declared tools/skills / thick architecture_profile → bind + promote react.
    _bind = resolve_core_chat_loop_binding(agent_type, frontmatter)
    skills_used: List[str] = list(_bind.get("skills") or [])
    tools_used: List[str] = list(_bind.get("tools") or [])
    create_agent_type = str(_bind.get("create_agent_type") or agent_type or "conversational")
    if _bind.get("promoted"):
        logging.getLogger("core.intents").info(
            "promote conversational→react for '%s' (tools=%s skills=%s ap=%s)",
            ctx.agent_name,
            tools_used,
            skills_used,
            _bind.get("architecture_profile") or "-",
        )
    try:
        # Non-conversational without explicit skills: corpus auto-discover (unchanged)
        if (
            not skills_used
            and create_agent_type != "conversational"
            and not list((frontmatter or {}).get("required_skills") or [])
        ):
            skill_reg = get_skill_registry()
            _agent_tags = (frontmatter.get("tags") or []) if frontmatter else []
            _agent_desc = str(frontmatter.get("description") or "") if frontmatter else ""
            _agent_cat = str(frontmatter.get("category") or "") if frontmatter else ""
            if _agent_desc or _agent_cat:
                _search_query = f"{_agent_desc} {_agent_cat} {' '.join(_agent_tags)}"
                _matches = skill_reg.search_corpus(_search_query, limit=5)
                skills_used = [m.get("name", "") for m in _matches if m.get("name")]
                if skills_used:
                    logging.getLogger("core.intents").info(
                        "auto-bind skills for '%s': %s", ctx.agent_name, skills_used
                    )
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Auto-select skill subset via intent classification (v2.4)
    if skills_used and frontmatter.get("auto_select_skills", True):
        try:
            from core.harness.routing.classifier import classify
            from core.schemas_routing import RoutingContext as _Rctx
            _rctx = _Rctx(
                user_message=ctx.user_input or "",
                agent_id=ctx.agent_name,
                agent_name=ctx.agent_name,
                available_skills=list(skills_used),
            )
            _routing = classify(_rctx)
            if _routing.confidence >= 0.80 and _routing.auto_filter_skill_ids:
                auto_skills = _routing.auto_filter_skill_ids
                if auto_skills and len(auto_skills) < len(skills_used):
                    skills_used = auto_skills
                    logging.info("auto_skill_select", extra={
                        "agent": ctx.agent_name, "intent": _routing.intent.value,
                        "confidence": round(_routing.confidence, 2),
                        "selected_skills": skills_used,
                    })
        except Exception:
            logging.getLogger(__name__).debug('Auto-select failure, not breaking execution', exc_info=True)

    # ── 4. Create and execute agent ──
    from core.harness.interfaces.agent import AgentConfig, AgentContext
    model = ctx.model
    if model is None:
        model = get_default_model()

    agent = create_agent(
        agent_type=create_agent_type,
        config=AgentConfig(name=ctx.agent_name, temperature=0.3, timeout=600, max_tokens=8192),
        model=model,
        system_prompt=system_prompt,
    )
    # Skills/tools via context — BaseAgent.execute() resolves; empty → direct_syscall
    agent_ctx = AgentContext(
        session_id=ctx.session_id,
        user_id=ctx.user_id,
        messages=message_history,
        skills=list(skills_used),
        tools=list(tools_used),
    )
    result = await agent.execute(agent_ctx)

    reply = ""
    if result.success:
        if isinstance(result.output, dict):
            reply = result.output.get("content", "") or str(result.output)
        else:
            reply = str(result.output) if result.output else ""
    else:
        error_detail = result.error or "Unknown error (agent execution failed)"
        if hasattr(result, 'metadata') and isinstance(result.metadata, dict):
            extra = result.metadata.get("error_detail") or result.metadata
        else:
            extra = ""
        reply = f"Agent error: {error_detail}{' — ' + str(extra) if extra else ''}"

    # ── Unwrap JSON formats from ReAct/agent outputs ──
    reply = _unwrap_agent_reply(reply)

    # ── Repetition guard: truncate degenerate LLM loops (2026-08-29) ──
    # Small local models (qwen2.5:3b) may repeat one phrase hundreds of times
    # instead of answering; keep the non-repeating prefix and mark the truncation.
    try:
        from core.harness.utils.repetition_guard import truncate_repetition
        reply, _repetition_truncated = truncate_repetition(reply)
        if _repetition_truncated:
            logging.getLogger("core.intents").warning(
                "repetition loop truncated for agent '%s' (session=%s)",
                ctx.agent_name, ctx.session_id,
            )
    except Exception:
        logging.getLogger(__name__).debug(
            "repetition guard skipped (non-critical)", exc_info=True)

    # ── 5. MemoryManager: save interaction ──
    try:
        from core.api.core_facade import get_memory_manager as _get_mem2  # P0-A2: 经 CoreFacade
        mgr = _get_mem2()
        await mgr.save_interaction(
            user_message=ctx.user_input, assistant_message=reply,
            session_id=ctx.session_id,
            metadata={"trace_id": trace_id, "agent_name": ctx.agent_name, "skills_used": skills_used},
        )
        memory_saved = True
    except Exception as e:
        logging.getLogger("core.intents").warning("save_interaction failed: %s", e)

    return ChatResult(
        reply=reply,
        trace_id=trace_id,
        skills_used=skills_used,
        memory_saved=memory_saved,
        metadata=ctx.metadata,
    )


async def core_execute(ctx: ExecuteContext) -> ExecuteResult:
    """Execute a pipeline with automatic subsystem activation.

    Args:
        ctx: ctx 参数。
    """
    import uuid as _uuid

    from core.api.core_facade import create_pipeline_session, validate_pipeline_stages
    from core.schemas_builder import BuilderSessionPhase, PipelineConfig

    trace_id = f"exec_{_uuid.uuid4().hex[:12]}"

    max_tokens = 100000
    max_retry = 3
    config = PipelineConfig(
        stages=ctx.stages,
        max_tokens_per_run=max_tokens,
        max_retry_attempts=max_retry,
    )
    diagnostics = validate_pipeline_stages(config.stages)

    session = create_pipeline_session(config=config, model=ctx.model)
    state = await session.start(
        project_id=ctx.metadata.get("project_id", trace_id),
        requirement=ctx.input_data.get("requirement", ""),
        prd_data=ctx.input_data.get("prd"),
        pm_chat_history=ctx.input_data.get("pm_chat_history"),
    )

    return ExecuteResult(
        success=bool(state.get("phase") != BuilderSessionPhase.failed.value),
        output=state,
        trace_id=trace_id,
        metadata={
            "diagnostics": diagnostics,
            "stages": len(ctx.stages),
        },
    )


async def core_query(ctx: QueryContext) -> QueryResult:
    """Execute a knowledge retrieval query.

    Args:
        ctx: ctx 参数。
    """
    import uuid as _uuid
    from core.api.core_facade import create_agent
    from core.api.facades.skill_tool_facade import get_skill_registry

    trace_id = f"query_{_uuid.uuid4().hex[:12]}"
    model = ctx.model or get_default_model()

    from core.api.core_facade import _async_prompt_resolve  # P0-A2: 经 CoreFacade
    agent = create_agent(
        agent_type="conversational",
        config={"name": "kb_query", "temperature": 0.3, "timeout": 300},
        model=model,
        system_prompt=await _async_prompt_resolve("kb-retrieval-assistant"),
    )

    skill_reg = get_skill_registry()
    for skill_name in ("kb_query", "doc_query"):
        try:
            if skill_reg.get(skill_name) and hasattr(agent, "add_skill"):
                agent.add_skill(skill_name)
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    from core.harness.interfaces.agent import AgentContext
    messages: List[Dict[str, str]] = [{"role": "user", "content": ctx.query_text}]
    result = await agent.execute(AgentContext(
        session_id=ctx.session_id or trace_id,
        user_id="system",
        messages=messages,
    ))

    answer = ""
    if result.success:
        answer = str(result.output) if result.output else ""
    else:
        answer = f"Query error: {result.error}"

    return QueryResult(
        answer=answer,
        trace_id=trace_id,
        metadata=ctx.metadata,
    )
