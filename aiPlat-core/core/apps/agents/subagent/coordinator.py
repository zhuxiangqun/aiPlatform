"""
Subagent Coordinator

Coordinates task execution across multiple Subagents.

Design: Each Subagent is a lightweight conversational agent with restricted
tool permissions. The coordinator dispatches tasks and collects summarized
results per §5.26 Subagent 摘要原则.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from .config import SubagentConfig, SubagentInstance
from .registry import get_subagent_registry

logger = logging.getLogger(__name__)


class ExecutionStrategy(Enum):
    """Execution strategy for multiple Subagents"""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    COORDINATED = "coordinated"


@dataclass
class SubagentResult:
    """Result from a Subagent execution"""
    subagent_name: str
    success: bool
    output: Optional[str] = None
    error: Optional[str] = None
    tool_calls: List[Dict] = field(default_factory=list)
    tokens_used: int = 0
    duration_ms: int = 0
    instance_id: str = ""  # continuable 编排：可续的 instance key（inproc:{session}:{name}）
    # Q7：独立子路径上的 brain host 可观测（shared 路径保持空）
    host_id: str = ""
    brain_hosts: List[str] = field(default_factory=list)


class SubagentCoordinator:
    """Coordinates execution of Subagents via conversational AI agents.

    Each Subagent runs as a lightweight conversational agent with restricted
    tool permissions. The coordinator creates agents, dispatches tasks, and
    collects summarized results for the parent agent.
    """

    def __init__(self, create_agent_fn=None, get_tool_registry_fn=None):
        """初始化。

        Args:
            create_agent_fn: create_agent_fn 参数。
            get_tool_registry_fn: get_tool_registry_fn 参数。
        """
        self._registry = None
        self._active_instances: Dict[str, SubagentInstance] = {}
        self._create_agent_fn = create_agent_fn
        self._get_tool_registry_fn = get_tool_registry_fn
        self._providers = {}

    # ── Provider registry (P1-A3) ──────────────────────────────

    def list_providers(self) -> List[str]:
        """List available subagent providers."""
        if not self._providers:
            from .providers import get_provider_factories
            self._providers = {name: factory(self)
                               for name, factory in get_provider_factories().items()}
        return sorted(self._providers.keys())

    def get_provider(self, name: str = ""):
        """Get a provider by name (default: AIPLAT_SUBAGENT_PROVIDER or in_process).

        Args:
            name: name 参数。
        """
        if not self._providers:
            self.list_providers()
        if not name:
            from .providers import default_provider_name
            name = default_provider_name()
        provider = self._providers.get(name)
        if provider is None:
            raise ValueError(
                f"Unknown subagent provider '{name}' — available: {self.list_providers()}")
        return provider
    
    async def _get_registry(self):
        if self._registry is None:
            self._registry = get_subagent_registry()
            await self._registry.initialize()
        return self._registry
    
    async def create_instance(
        self,
        name: str,
        session_id: str,
        custom_config: Optional[SubagentConfig] = None
    ) -> SubagentInstance:
        """Create a new Subagent instance。

        Args:
            name: name 参数。
            session_id: 会话 ID。
            custom_config: custom_config 参数。
        """
        registry = await self._get_registry()
        
        if custom_config:
            config = custom_config
        else:
            config = registry.get(name)
            if not config:
                raise ValueError(f"Subagent '{name}' not found in registry")
        
        instance = SubagentInstance(
            config=config,
            session_id=session_id,
            state="created",
            created_at=datetime.now(timezone.utc).isoformat()
        )
        
        self._active_instances[f"{session_id}:{name}"] = instance
        return instance
    
    async def execute_single(
        self,
        task: str,
        subagent_name: str,
        context: Optional[List[Dict]] = None,
        *,
        isolate_context: bool = True,  # P1-2: 隔离上下文, 仅返回摘要
        read_only_context: bool = False,  # P1-2: 只读父 context 摘要 (≤500 tokens)
        shared_session: bool = False,  # Phase E / A0-7: explicit share only
        host_id: str = "",  # Q7 many-brains：显式 stamp 子边 host
    ) -> SubagentResult:
        """Execute a single Subagent via a conversational AI agent.

        Args:
            task: task 参数。
            subagent_name: subagent_name 参数。
            context: context 参数。
            isolate_context: isolate_context 参数。
            read_only_context: read_only_context 参数。
            shared_session: True 时与父共享 session（不得冒充 Q7 金路径）。
            host_id: 可选 brain host stamp；空则读 ``AIPLAT_HOST_ID``/local。
        """
        start_time = datetime.now(timezone.utc)
        _parent_session_id = ""
        _child_edge: Dict[str, Any] = {}
        try:
            from core.harness.execution.subagent_discipline import (
                condense_return,
                max_return_chars,
                resolve_isolate_context,
            )
            isolate_context, _iso_meta = resolve_isolate_context(isolate_context)
            if _iso_meta.get("coerced"):
                logger.info(
                    "subagent isolate_context coerced True (mode=%s)",
                    _iso_meta.get("mode"),
                )
            _max_ret = max_return_chars()

            # Phase E / Q7: default independent child session via session_events
            _parent_session_id = ""
            _child_edge: Dict[str, Any] = {}
            try:
                from core.harness.kernel.execution_context import get_active_request_context
                from core.harness.execution.session_events import spawn_child_session

                _req = get_active_request_context()
                _parent_session_id = str(
                    getattr(_req, "session_id", None) or ""
                ).strip() or f"parent-{datetime.now(timezone.utc).timestamp()}"
                _child_edge = spawn_child_session(
                    _parent_session_id,
                    shared_session=bool(shared_session),
                    label=str(subagent_name or ""),
                    host_id=str(host_id or ""),
                )
                _session_id = str(_child_edge.get("child_session_id") or "")
            except Exception:
                logger.debug("spawn_child_session failed; fallback local id", exc_info=True)
                _session_id = f"task-{datetime.now(timezone.utc).timestamp()}"
            instance = await self.create_instance(
                name=subagent_name,
                session_id=_session_id
            )
            instance.state = "running"
            _inst_key = f"{_session_id}:{subagent_name}"  # continuable 编排 instance key
            instance.started_at = datetime.now(timezone.utc).isoformat()

            # Build conversation context from system prompt + task
            messages: List[Dict[str, str]] = []
            if instance.config.system_prompt:
                messages.append({"role": "system", "content": instance.config.system_prompt})
            if context:
                if isolate_context:
                    # P1-2: Isolated mode — only pass a brief summary, not full history
                    summary_parts = []
                    for msg in context[-3:]:  # Last 3 messages only
                        content = str(msg.get("content", ""))[:200]
                        if content:
                            summary_parts.append(content)
                    if summary_parts:
                        messages.append({"role": "system", "content": "[上下文摘要] " + " | ".join(summary_parts)})
                elif read_only_context:
                    # Read-only mode: pass a compact summary (≤500 tokens)
                    context_text = " ".join(str(m.get("content", ""))[:150] for m in context[-5:])
                    messages.append({"role": "system", "content": f"[只读上下文] {context_text[:500]}"})
                else:
                    for msg in context:
                        messages.append({
                            "role": msg.get("role", "user"),
                            "content": str(msg.get("content", "")),
                        })
            messages.append({"role": "user", "content": task})

            # Create agent via injected factory (DI) or fallback to import
            if self._create_agent_fn:
                create_agent = self._create_agent_fn
                get_tool_registry = self._get_tool_registry_fn
            else:
                from core.api.core_facade import create_agent, get_tool_registry
            agent = create_agent(
                agent_type="conversational",
                config={
                    "name": f"subagent-{subagent_name}",
                    "timeout": instance.config.timeout,
                    "max_tokens": instance.config.max_context_tokens,
                },
                system_prompt=instance.config.system_prompt,
            )
            instance.agent_ref = agent  # continuable 编排：保留 agent 复用会话

            available_tools = instance.config.allowed_tools[:]
            tool_registry = get_tool_registry()
            for tool_name in available_tools:
                if instance.config.can_use_tool(tool_name):
                    tool = tool_registry.get(tool_name) if hasattr(tool_registry, "get") else None
                    if tool and hasattr(agent, "add_tool"):
                        agent.add_tool(tool)

            # Execute and collect output
            import uuid as _uuid
            from core.harness.interfaces.agent import AgentContext
            agent_ctx = AgentContext(
                session_id=f"subagent-{subagent_name}",
                user_id="subagent_coordinator",
                messages=messages,
                variables={"_run_id": f"run_{_uuid.uuid4().hex[:16]}"},
            )

            # ── Propagate parent's workspace context (toolset + mcp_ids) to child agent ──
            sub_ws_token = None
            try:
                from core.harness.kernel.execution_context import (
                    get_active_workspace_context,
                    set_active_workspace_context,
                    reset_active_workspace_context,
                    ActiveWorkspaceContext,
                )
                parent_ws = get_active_workspace_context()
                if parent_ws:
                    sub_ws_token = set_active_workspace_context(
                        ActiveWorkspaceContext(
                            toolset=getattr(parent_ws, "toolset", None),
                            mcp_ids=list(getattr(parent_ws, "mcp_ids", []) or []) or None,
                            repo_root=getattr(parent_ws, "repo_root", None),
                        )
                    )
            except Exception:
                sub_ws_token = None

            # ── Also propagate request context (user_id, session_id) to sub-agent ──
            req_token = None
            try:
                from core.harness.kernel.execution_context import (
                    get_active_request_context,
                    set_active_request_context,
                    reset_active_request_context,
                    ActiveRequestContext,
                )
                parent_req = get_active_request_context()
                if parent_req:
                    req_token = set_active_request_context(
                        ActiveRequestContext(
                            user_id=getattr(parent_req, "user_id", "subagent_coordinator"),
                            session_id=getattr(parent_req, "session_id", f"subagent-{subagent_name}"),
                            entrypoint="subagent",
                        )
                    )
            except Exception:
                req_token = None

            try:
                result = await agent.execute(agent_ctx)
            finally:
                if req_token is not None:
                    try:
                        from core.harness.kernel.execution_context import reset_active_request_context
                        reset_active_request_context(req_token)
                    except Exception as e:
                        logging.debug(str(e), exc_info=True)
                if sub_ws_token is not None:
                    try:
                        from core.harness.kernel.execution_context import reset_active_workspace_context
                        reset_active_workspace_context(sub_ws_token)
                    except Exception as e:
                        logging.debug(str(e), exc_info=True)

            if result.success:
                output = result.output or ""
                if isinstance(output, dict):
                    output = output.get("content", str(output))
                # Summarize + hard envelope (budget / protocol) for parent loop
                summarized = await self._summarize_output(str(output), max_chars=_max_ret)
                summarized = condense_return(summarized, max_chars=_max_ret)
                duration = int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
                instance.state = "completed"
                instance.completed_at = datetime.now(timezone.utc).isoformat()
                # Phase E: write summary onto parent event log (Q7 traceability)
                _brain_hosts: List[str] = []
                _host_id = str(_child_edge.get("host_id") or "")
                if _parent_session_id and _child_edge.get("child_session_id"):
                    try:
                        from core.harness.execution.session_events import (
                            assert_q7_gold_path,
                            record_child_summary,
                        )

                        record_child_summary(
                            _parent_session_id,
                            str(_child_edge["child_session_id"]),
                            summarized,
                            run_id=str(_child_edge.get("parent_run_id") or ""),
                            host_id=_host_id,
                        )
                        # 为什么：独立子路径生产硬门；shared_session 永不调用 assert
                        if not bool(_child_edge.get("shared_session")):
                            _view = assert_q7_gold_path(_parent_session_id)
                            _brain_hosts = list(_view.get("brain_hosts") or [])
                    except ValueError:
                        raise
                    except Exception:
                        logger.debug("record_child_summary failed", exc_info=True)
                return SubagentResult(
                    subagent_name=subagent_name,
                    success=True,
                    output=summarized,
                    tokens_used=getattr(result, "tokens_used", 0) or 0,
                    duration_ms=duration,
                    instance_id=_inst_key,
                    host_id=_host_id,
                    brain_hosts=_brain_hosts,
                )
            else:
                duration = int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
                instance.state = "error"
                return SubagentResult(
                    subagent_name=subagent_name,
                    success=False,
                    error=str(getattr(result, "error", "Agent execution failed")),
                    duration_ms=duration,
                    instance_id=_inst_key,
                )
        except Exception as e:
            logger.error(f"Subagent '{subagent_name}' failed: {e}")
            duration = int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
            return SubagentResult(
                subagent_name=subagent_name,
                success=False,
                error=str(e),
                duration_ms=duration,
            )

    async def continue_execution(
        self,
        instance_id: str,
        message: str,
    ) -> SubagentResult:
        """Continue a settled subagent via its retained agent (DSH continuable).

        Args:
            instance_id: instance 标识。
            message: message 参数。
        """
        if instance_id not in self._active_instances:
            return SubagentResult(
                subagent_name=instance_id,
                success=False,
                error=f"unknown subagent instance: {instance_id}",
            )
        instance = self._active_instances[instance_id]
        agent = getattr(instance, "agent_ref", None)
        if agent is None:
            return SubagentResult(
                subagent_name=instance_id,
                success=False,
                error=f"subagent '{instance_id}' has no retained agent (cannot continue)",
            )
        start_time = datetime.now(timezone.utc)
        try:
            import uuid as _uuid
            from core.harness.interfaces.agent import AgentContext

            instance.state = "running"
            agent_ctx = AgentContext(
                session_id=instance.session_id,
                user_id="subagent_coordinator",
                messages=[{"role": "user", "content": message}],
                variables={"_run_id": f"run_{_uuid.uuid4().hex[:16]}"},
            )
            result = await agent.execute(agent_ctx)
            if result.success:
                output = result.output or ""
                if isinstance(output, dict):
                    output = output.get("content", str(output))
                from core.harness.execution.subagent_discipline import condense_return, max_return_chars
                _max_ret = max_return_chars()
                summarized = await self._summarize_output(str(output), max_chars=_max_ret)
                summarized = condense_return(summarized, max_chars=_max_ret)
                duration = int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
                instance.state = "completed"
                instance.completed_at = datetime.now(timezone.utc).isoformat()
                return SubagentResult(
                    subagent_name=instance_id,
                    success=True,
                    output=summarized,
                    tokens_used=getattr(result, "tokens_used", 0) or 0,
                    duration_ms=duration,
                )
            instance.state = "error"
            return SubagentResult(
                subagent_name=instance_id,
                success=False,
                error=str(getattr(result, "error", "agent continuation failed")),
                duration_ms=int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000),
            )
        except Exception as e:
            logger.error(f"Subagent continuation '{instance_id}' failed: {e}")
            return SubagentResult(
                subagent_name=instance_id,
                success=False,
                error=str(e),
                duration_ms=int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000),
            )

    async def execute_with_provider(
        self,
        task: str,
        subagent_name: str,
        context: Optional[List[Dict]] = None,
        *,
        provider: str = "",
    ) -> SubagentResult:
        """Execute a subagent via a named provider (P1-A3).

        Args:
            task: task 参数。
            subagent_name: subagent_name 参数。
            context: context 参数。
            provider: provider 参数。
        """
        from .providers import ProviderResult
        prov = self.get_provider(provider)
        if not prov.capabilities.start:
            return SubagentResult(
                subagent_name=subagent_name,
                success=False,
                output="",
                error=f"Provider '{prov.name}' does not support start",
            )
        result: ProviderResult = await prov.start(
            name=subagent_name, task=task, context=context)
        from core.harness.execution.subagent_discipline import condense_return
        return SubagentResult(
            subagent_name=subagent_name,
            success=result.ok,
            output=condense_return(result.output) if result.ok else "",
            error=result.error if not result.ok else "",
        )

    @staticmethod
    def _filter_protocol_violations(output: str) -> str:
        """确定性移除协议禁止的内容（CLAODE.md §5.26 强制执行）。

        在摘要流程最前面运行——不依赖 LLM 判断，100% 确定性。
        """
        import re

        # 1. 代码块: ```...``` → [code removed]
        output = re.sub(r'```[\s\S]*?```', '[code removed]', output)

        # 2. 工具调用链: "Action:" / "sys_tool_call" / "调用工具" 行
        output = re.sub(
            r'(?:^(?:Action|Tool call|调用工具|sys_tool_call|sys_skill_call)[:\s]+.*(?:\n|$))+',
            '[tool calls removed]\n', output, flags=re.MULTILINE | re.IGNORECASE)

        # 3. 推理标记: "Thought:" / "Let me think" / "思考：" / "推理："
        output = re.sub(
            r'^(?:Thought|Let me think|思考|推理|Reasoning)[:\s]+.*(?:\n|$)',
            '', output, flags=re.MULTILINE | re.IGNORECASE)

        return output.strip()


    @staticmethod
    async def _summarize_output(output: str, max_chars: int = 800) -> str:
        """v2.0: 智能摘要 — 4 层降级策略，全部确定性。

        第 0 层: 正则过滤协议禁止内容（100% 确定性）
        第 1 层: 5 级上下文压缩（保留关键语义信息）
        第 2 层: LLM 轻量格式化摘要（输入已清理，LLM 只需提取结论）
        第 3 层: 安全截断（在句号/换行边界断开）
        """
        # ── 第 0 层: 协议强制过滤 ──
        output = SubagentCoordinator._filter_protocol_violations(output)

        if len(output) <= max_chars:
            return output

        # ── 第 1 层: 上下文压缩 ──
        try:
            from core.harness.memory.manager import MemoryManager
            mgr = MemoryManager()
            if hasattr(mgr, '_compression') and mgr._compression is not None:
                compressed = await mgr._compression.compress_lightweight(
                    output, target_chars=max_chars)
                if compressed and len(compressed) > 0 and len(compressed) < len(output) * 0.8:
                    return compressed[:max_chars]
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

        # ── 第 2 层: LLM 轻量摘要（经 doc_compressor 统一通道 — §57 上下文组装合规）──
        try:
            from core.harness.knowledge.doc_compressor import llm_summarize
            content = await llm_summarize(
                output, max_chars=max_chars,
                trace_context={"source": "subagent_summarize"},
            )
            if content and len(content) > 10:
                return content[:max_chars]
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

        # ── 第 3 层: 安全截断 ──
        return SubagentCoordinator._safe_truncate(output, max_chars)


    @staticmethod
    def _safe_truncate(text: str, max_chars: int) -> str:
        """在最近句号/换行边界断开，不破坏句子完整性。"""
        if len(text) <= max_chars:
            return text
        cut = text[:max_chars]
        for sep in ['\n\n', '。', '. ', '\n', '，', ', ']:
            idx = cut.rfind(sep)
            if idx > max_chars * 0.6:
                return cut[:idx + len(sep)] + f"\n\n... [从 {len(text)} 字符摘要]"
        return cut + f"\n\n... [从 {len(text)} 字符摘要]"
    
    async def execute_parallel(
        self,
        task: str,
        subagent_names: List[str],
        context: Optional[List[Dict]] = None,
        *,
        provider: str = "",
        host_ids: Optional[List[str]] = None,
    ) -> List[SubagentResult]:
        """Execute multiple Subagents in parallel.

        Args:
            task: task 参数。
            subagent_names: subagent_names 参数。
            context: context 参数。
            provider: provider 参数。
            host_ids: 可选与 names 对齐的 brain host stamp 列表（Q7 many-brains）。
        """
        hosts = list(host_ids or [])
        if provider:
            from .providers import default_provider_name

            prov_name = provider or default_provider_name()
            results = await asyncio.gather(
                *[self.execute_with_provider(task, name, context, provider=prov_name)
                  for name in subagent_names],
                return_exceptions=True
            )
        else:
            results = await asyncio.gather(
                *[
                    self.execute_single(
                        task,
                        name,
                        context,
                        host_id=(hosts[i] if i < len(hosts) else ""),
                    )
                    for i, name in enumerate(subagent_names)
                ],
                return_exceptions=True
            )

        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append(SubagentResult(
                    subagent_name=subagent_names[i],
                    success=False,
                    error=str(result)
                ))
            else:
                processed_results.append(result)

        return processed_results

    # ── Continuable orchestration (P1-A3, DSH continuation) ──────────────────

    async def send_message(self, instance_id: str, message: str) -> SubagentResult:
        """Resume a settled subagent via its provider (DSH send_message tool).

        Args:
            instance_id: instance 标识。
            message: message 参数。
        """
        from .providers import default_provider_name

        prov = self.get_provider(default_provider_name())
        if not prov.capabilities.continuation:
            return SubagentResult(
                subagent_name=instance_id,
                success=False,
                error=f"Provider '{prov.name}' does not support continuation",
            )
        result = await prov.continuation(instance_id=instance_id, message=message)
        return SubagentResult(
            subagent_name=instance_id,
            success=result.ok,
            output=result.output if result.ok else "",
            error=result.error if not result.ok else "",
        )

    def get_instance_status(self) -> Dict[str, str]:
        """Three-state view of active subagents (DSH running/waiting/settled)."""
        status: Dict[str, str] = {}
        for key, inst in self._active_instances.items():
            st = getattr(inst, "state", "unknown")
            if st in ("completed", "failed", "cancelled", "error", "settled"):
                status[key] = "settled"
            elif st in ("created", "queued"):
                status[key] = "waiting"
            else:
                status[key] = "running"
        return status

    async def interrupt_instance(self, session_id: str, name: str) -> bool:
        """Cancel a running subagent, delegating to its provider if available.

        Args:
            session_id: 会话 ID。
            name: name 参数。
        """
        cancelled = await self.cancel_instance(session_id, name)
        if cancelled:
            return True
        from .providers import default_provider_name

        prov = self.get_provider(default_provider_name())
        return await prov.interrupt(instance_id=f"{session_id}:{name}")
    
    async def execute_sequential(
        self,
        task: str,
        subagent_names: List[str],
        context: Optional[List[Dict]] = None,
        *,
        host_ids: Optional[List[str]] = None,
    ) -> List[SubagentResult]:
        """Execute multiple Subagents sequentially。

        Args:
            task: task 参数。
            subagent_names: subagent_names 参数。
            context: context 参数。
            host_ids: 可选与 names 对齐的 brain host stamp（Q7 many-brains）。
        """
        results = []
        current_context = context or []
        hosts = list(host_ids or [])

        for i, name in enumerate(subagent_names):
            result = await self.execute_single(
                task,
                name,
                current_context,
                host_id=(hosts[i] if i < len(hosts) else ""),
            )
            results.append(result)
            
            # Add result to context for next Subagent
            if result.success and result.output:
                current_context.append({
                    "role": "assistant",
                    "content": f"[{name}] {result.output}"
                })
        
        return results
    
    async def execute_coordinated(
        self,
        task: str,
        subagent_names: List[str],
        context: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """Execute with coordinator pattern - analyze task and dispatch。

        Args:
            task: task 参数。
            subagent_names: subagent_names 参数。
            context: context 参数。
        """
        # First, analyze task to determine dispatch strategy
        analysis = self._analyze_task(task)
        
        if analysis["requires_parallel"]:
            sub_results = await self.execute_parallel(task, subagent_names, context)
        else:
            sub_results = await self.execute_sequential(task, subagent_names, context)
        
        # Aggregate results
        return self.aggregate_results(sub_results)
    
    def _analyze_task(self, task: str) -> Dict[str, Any]:
        """Analyze task to determine execution strategy"""
        task_lower = task.lower()
        
        return {
            "requires_parallel": any(kw in task_lower for kw in [
                "review", "analyze", "check", "audit", "multiple"
            ]),
            "estimated_complexity": "high" if "complex" in task_lower else "medium",
            "requires_coordination": "coordinate" in task_lower or "orchestrate" in task_lower
        }
    
    def aggregate_results(self, results: List[SubagentResult]) -> Dict[str, Any]:
        """Aggregate results from multiple Subagents。

        Args:
            results: results 参数。
        """
        successful = [r for r in results if r.success]
        failed = [r for r in results if not r.success]
        
        total_tokens = sum(r.tokens_used for r in results)
        total_duration = sum(r.duration_ms for r in results)
        
        aggregated_output = "\n\n".join([
            f"## {r.subagent_name}\n{r.output or r.error}"
            for r in results
        ])
        
        return {
            "success": len(failed) == 0,
            "total_subagents": len(results),
            "successful": len(successful),
            "failed": len(failed),
            "output": aggregated_output,
            "results": results,
            "total_tokens": total_tokens,
            "total_duration_ms": total_duration
        }
    
    async def cancel_instance(self, session_id: str, name: str) -> bool:
        """Cancel a running Subagent instance。

        Args:
            session_id: 会话 ID。
            name: name 参数。
        """
        key = f"{session_id}:{name}"
        if key in self._active_instances:
            self._active_instances[key].state = "cancelled"
            return True
        return False
    
    def get_active_instances(self) -> Dict[str, SubagentInstance]:
        """Get all active instances"""
        return self._active_instances.copy()


# Global coordinator instance
_coordinator: Optional[SubagentCoordinator] = None


def get_subagent_coordinator(create_agent_fn=None, get_tool_registry_fn=None) -> SubagentCoordinator:
    """Get global Subagent coordinator. Optional DI callables for agent creation.

    Args:
        create_agent_fn: create_agent_fn 参数。
        get_tool_registry_fn: get_tool_registry_fn 参数。
    """
    global _coordinator
    if _coordinator is None:
        _coordinator = SubagentCoordinator(
            create_agent_fn=create_agent_fn,
            get_tool_registry_fn=get_tool_registry_fn,
        )
    return _coordinator


__all__ = [
    "ExecutionStrategy",
    "SubagentResult",
    "SubagentCoordinator",
    "get_subagent_coordinator"
]