"""
ReActLoop — main execution loop facade.

Coordinates: reason → act → observe cycle.
Heavy lifting delegated to sub-modules (extracted for SRP per §5.75):
  - .inference.reason()
  - .state_mgr.{persist,apply,load,restate}_*
  - .compressor.{compact_messages,apply_context_shaping}
  - .graph_injector.{inject_graph_context,inject_memory_reminders}
"""
from core.harness.knowledge.domain_router import DomainRouter
from typing import Any, Dict, List, Optional
import logging
import os

from .base import BaseLoop
from ...interfaces.loop import (
    ILoop, LoopState, LoopConfig,
)
from ...infrastructure.hooks import HookManager
from ...kernel.runtime import get_kernel_runtime

# ── Delegates ──
from .inference import reason
from .state_mgr import (
    persist_run_state, apply_todo_done_markers,
    load_run_state_for_prompt, restate_and_persist_run_state,
)
from .compressor import compact_messages, apply_context_shaping
from .graph_injector import inject_graph_context, inject_memory_reminders, inject_ontology_context
from .react_routing import ReActRoutingMixin
from .react_dispatch import ReActDispatchMixin
from .react_acceptance import ReActAcceptanceMixin
from .react_learning import ReActLearningMixin
from .react_step import ReActStepMixin
from .react_catalog import ReActCatalogMixin

class ReActLoop(
    ReActStepMixin,
    ReActDispatchMixin,
    ReActAcceptanceMixin,
    ReActLearningMixin,
    ReActCatalogMixin,
    ReActRoutingMixin,
    BaseLoop,
):
    """
    ReAct (Reasoning + Acting) Execution Loop

    Implements the ReAct pattern:
    - Reasoning: LLM decides what action to take
    - Acting: Execute the action (Skill or Tool)
    - Observing: Process the result

    Skill vs Tool distinction:
    - Skill: Internal capability, executed within Agent (e.g., text generation, code analysis)
    - Tool: External interface, called outside Agent (e.g., API, database, web search)
    """

    def __init__(
        self,
        config: Optional[LoopConfig] = None,
        hook_manager: Optional[HookManager] = None,
        model: Optional[Any] = None,
        skills: Optional[List[Any]] = None,
        tools: Optional[List[Any]] = None,
        approval_manager: Optional[Any] = None
    ):
        """初始化。
        Args:
            config: config 参数。
            hook_manager: hook_manager 参数。
            model: 模型名。
            skills: skills 参数。
            tools: tools 参数。
            approval_manager: approval_manager 参数。
        """
        super().__init__(config, hook_manager)
        self._model = model
        self._skills = skills or []
        self._tools = tools or []
        self._approval_manager = approval_manager
        self._current_node = "reason"
        self._quality_history: List[Any] = []
        self._iters_since_skill: int = 0
        self._iters_since_memory: int = 0

        # PR #2: inject ControlProfile into _config for get_active_profile() to read
        if hasattr(self._config, "__dict__"):
            try:
                from core.harness.meta.profile_registry import get_active_profile
                self._config.control_profile = get_active_profile()
            except (ImportError, AttributeError):
                self._config.control_profile = None

    # acceptance / done_verify → ReActAcceptanceMixin (Phase 2)
    def set_model(self, model: Any) -> None:
        """set_model。
        Args:
            model: 模型名。
        """
        self._model = model

    def set_skills(self, skills: List[Any]) -> None:
        """set_skills。
        Args:
            skills: skills 参数。
        """
        self._skills = skills

    def set_tools(self, tools: List[Any]) -> None:
        """set_tools。
        Args:
            tools: tools 参数。
        """
        self._tools = tools

    def set_approval_manager(self, manager: Any) -> None:
        """set_approval_manager。
        Args:
            manager: manager 参数。
        """
        self._approval_manager = manager

    def _approval_check(self, tool_name: str, context: Dict[str, Any]) -> None:
        """Legacy check tool approval via ApprovalManager (deprecated).

        Phase 3+: approval should be enforced by PolicyGate inside sys_tool_call/sys_skill_call.
        This loop-level approval check is kept only for backward compatibility and is OFF by default
        to avoid double-approval / inconsistent state machines.
        """
        if os.getenv("AIPLAT_LOOP_ENFORCE_APPROVAL", "false").lower() not in ("1", "true", "yes", "y"):
            return
        if not self._approval_manager:
            return
        try:
            from ...infrastructure.approval import ApprovalContext, RequestStatus
            user_id = context.get("user_id", "system")
            session_id = context.get("session_id") or DomainRouter.default_session()
            approval_ctx = ApprovalContext(
                session_id=session_id,
                user_id=user_id,
                operation=f"tool:{tool_name}",
                operation_context={"tool": tool_name, "context": context}
            )
            request = self._approval_manager.check_and_request(approval_ctx)
            if request.status in (RequestStatus.PENDING, RequestStatus.REJECTED):
                raise RuntimeError(f"Tool '{tool_name}' not approved: {request.result.comments if request.result else 'pending'}")
        except RuntimeError:
            raise
        except Exception as e:
            logging.warning(str(e), exc_info=True)

    def _get_skill(self, name: str) -> Optional[Any]:
        """Get skill by name"""
        for skill in self._skills:
            if hasattr(skill, 'name') and skill.name == name:
                return skill
            if hasattr(skill, '_config') and skill._config.name == name:
                return skill
        return None

    def _get_tool(self, name: str) -> Optional[Any]:
        """Get tool by name"""
        for tool in self._tools:
            if hasattr(tool, 'name') and tool.name == name:
                return tool
        return None

    # step / act / observe → ReActStepMixin (Phase 2)

    # ── DELEGATED to state_mgr.py (extracted for SRP per §5.75) ──
    async def _persist_run_state(self, state: LoopState, *, source: str, extra: Optional[Dict[str, Any]] = None):
        """Delegate to state_mgr.persist_run_state — extracted from loop.py."""
        return await persist_run_state(state, source=source, extra=extra)
    # ── DELEGATED to state_mgr.py (extracted for SRP per §5.75) ──
    async def _apply_todo_done_markers(self, state: LoopState, text: str, *, source: str):
        """Delegate to state_mgr.apply_todo_done_markers — extracted from loop.py."""
        return await apply_todo_done_markers(state, text=text, source=source)
    # ── DELEGATED to inference.py (extracted for SRP per §5.75) ──
    async def _reason(self, state: LoopState):
        """Delegate to inference.reason — extracted from loop.py."""
        return await reason(state, self._model, self._config, self._skills, self._tools, loop=self)
    # ── DELEGATED to state_mgr.py (extracted for SRP per §5.75) ──
    async def _load_run_state_for_prompt(self, state: LoopState):
        """Delegate to state_mgr.load_run_state_for_prompt — extracted from loop.py."""
        return await load_run_state_for_prompt(state)
    # ── DELEGATED to state_mgr.py (extracted for SRP per §5.75) ──
    async def _maybe_restate_and_persist_run_state(self, state: LoopState):
        """Delegate to state_mgr.restate_and_persist_run_state — extracted from loop.py."""
        return await restate_and_persist_run_state(state)
    def _estimate_context_stats(self, state: LoopState) -> Dict[str, Any]:
        """Cheap best-effort context size estimation."""
        msgs = state.context.get("messages")
        msg_count = len(msgs) if isinstance(msgs, list) else 0
        chars = 0
        if isinstance(msgs, list):
            for m in msgs:
                if isinstance(m, dict):
                    chars += len(str(m.get("content") or ""))
        return {
            "message_count": msg_count,
            "message_chars": chars,
            "step_count": int(getattr(state, "step_count", 0) or 0),
            "budget_remaining": float(getattr(state, "budget_remaining", 0) or 0),
        }

    async def _append_run_event(self, state: LoopState, *, event_type: str, payload: Dict[str, Any]) -> None:
        """Append run event for observability (best-effort)."""
        try:
            run_id = state.context.get("_run_id") or state.context.get("run_id")
            trace_id = state.context.get("_trace_id") or state.context.get("trace_id")
            tenant_id = state.context.get("_tenant_id") or state.context.get("tenant_id")
            if not run_id:
                return
            runtime = get_kernel_runtime()
            store = getattr(runtime, "execution_store", None) if runtime else None
            if store is None or not hasattr(store, "append_run_event"):
                return
            await store.append_run_event(
                run_id=str(run_id),
                event_type=str(event_type),
                payload=payload or {},
                trace_id=str(trace_id) if trace_id else None,
                tenant_id=str(tenant_id) if tenant_id else None,
            )
        except Exception:
            return

    # ── DELEGATED to compressor.py (extracted for SRP per §5.75) ──
    async def _apply_context_shaping_pipeline(self, state: LoopState):
        """Delegate to compressor.apply_context_shaping — extracted from loop.py."""
        return await apply_context_shaping(state, self._config, loop=self)
    # learning / memory side-effects → ReActLearningMixin (Phase 2)

    # ── DELEGATED to graph_injector.py (extracted for SRP per §5.75) ──
    async def _try_inject_graph_context(self, state: LoopState):
        """Delegate to graph_injector.inject_graph_context — extracted from loop.py."""
        return await inject_graph_context(state)
    # ── DELEGATED to graph_injector.py (extracted for SRP per §5.75) ──
    async def _try_inject_memory_reminders(self, state: LoopState):
        """Delegate to graph_injector.inject_memory_reminders — extracted from loop.py."""
        return await inject_memory_reminders(state)

    async def _try_inject_ontology_context(self, state: LoopState):
        """Delegate to graph_injector.inject_ontology_context (v2.6)."""
        return await inject_ontology_context(state)
    # ── DELEGATED to compressor.py (extracted for SRP per §5.75) ──
    async def _maybe_compact_messages(self, state: LoopState):
        """Delegate to compressor.compact_messages — extracted from loop.py."""
        return await compact_messages(state, self._config, loop=self)
    def _build_compaction_prompt(self, ids_list: list, head: list) -> str:
        """Build compaction prompt from template (§8: engine code must not contain business SOP)."""
        from core.harness.assembly.compaction_prompt import get_compaction_prompt
        history_lines = [f"{m.get('role','user')}: {m.get('content','')}" for m in head if isinstance(m, dict)]
        return get_compaction_prompt(identifiers=ids_list, history_lines=history_lines)

    # tools/skills catalog → ReActCatalogMixin (Phase 2)

from .plan_execute_loop import PlanExecuteLoop  # Phase 2 extract; re-export stable
def create_loop(
    loop_type: str = "react",
    config: Optional[LoopConfig] = None,
    **kwargs
) -> ILoop:
    """
    Factory function to create execution loop

    Args:
        loop_type: Type of loop ("react", "plan_execute")
        config: Loop configuration
        **kwargs: Additional arguments

    Returns:
        ILoop: Execution loop instance
    """
    if loop_type == "react":
        return ReActLoop(config=config, **kwargs)
    elif loop_type == "plan_execute":
        return PlanExecuteLoop(config=config, **kwargs)
    else:
        return BaseLoop(config=config)
