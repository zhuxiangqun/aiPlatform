"""Plan-Execute Loop（从 _facade 迁出，Phase 2）。

职责：两阶段 plan → execute；完成前 done_verify / receipt 封口。
非目标：ReAct 主循环、上下文压缩、图注入。
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

from core.harness.knowledge.domain_router import DomainRouter
from core.harness.infrastructure.hooks import HookManager, HookPhase
from core.harness.syscalls import sys_llm_generate, sys_skill_call, sys_tool_call
from core.harness.assembly import PromptAssembler
from core.harness.execution.tool_calling import parse_action_call
from core.harness.interfaces.loop import (
    LoopState,
    LoopStateEnum,
    LoopConfig,
    ILoop,
)

from .base import BaseLoop

class PlanExecuteLoop(BaseLoop):

    """

    Plan-Execute Loop

    

    Implements two-phase execution:

    - Plan: Analyze task and create execution plan

    - Execute: Execute plan steps using available tools/skills

    """



    def __init__(

        self,

        config: Optional[LoopConfig] = None,

        hook_manager: Optional[HookManager] = None,

        model: Optional[Any] = None,

        skills: Optional[List[Any]] = None,

        tools: Optional[List[Any]] = None

    ):

        """初始化。

        Args:
            config: config 参数。
            hook_manager: hook_manager 参数。
            model: 模型名。
            skills: skills 参数。
            tools: tools 参数。
        """
        super().__init__(config, hook_manager)

        self._model = model

        self._skills = skills or []

        self._tools = tools or []

        self._plan_steps: List[Dict[str, Any]] = []

        self._current_node = "plan"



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

    def _plan_done_verify_reason(self, state: LoopState) -> Optional[str]:
        """Plan-execute has no ReAct acceptance gate; check before FINISHED."""
        from core.harness.execution.execution_seal import check_done_verify

        return check_done_verify(
            state.context if isinstance(state.context, dict) else None
        )

    def _bind_plan_completion(self, state: LoopState) -> str:
        """Same completion-receipt contract as ReAct DONE (prefix, keep original)."""
        from core.harness.execution.execution_seal import seal_answer_with_receipts

        raw = str(state.context.get("output") or "")
        text, seal = seal_answer_with_receipts(
            raw, state.context if isinstance(state.context, dict) else None
        )
        state.context["output"] = text
        state.context["_completion_seal"] = seal
        return seal

    def _plan_seal_block_reason(self, state: LoopState) -> Optional[str]:
        """Coding deliverable veto + done_verify (receipts already bound)."""
        from core.harness.execution.execution_seal import coding_deliverable_veto

        veto = coding_deliverable_veto(
            state.context if isinstance(state.context, dict) else {},
            skills=getattr(self, "_skills", None),
        )
        if veto:
            return veto
        return self._plan_done_verify_reason(state)

    def _seal_plan_finish(self, state: LoopState) -> Optional[str]:
        """Bind receipts + coding/done_verify in one seal pass. Block reason or None."""
        from core.harness.execution.execution_seal import seal_before_finish

        _seal, block = seal_before_finish(
            state.context if isinstance(state.context, dict) else {},
            skills=getattr(self, "_skills", None),
            bind_receipts=True,
        )
        return block

    def _record_plan_step_receipt(
        self, state: LoopState, *, tool: str, result: Any
    ) -> None:
        """Append tool/skill receipts so PlanExecute seal can bind fix/path claims."""
        try:
            from core.harness.execution.completion_receipt import (
                infer_receipt_status,
                record_tool_receipt,
            )

            name = str(tool or "").strip()
            status = infer_receipt_status(result)
            record_tool_receipt(
                state.context if isinstance(state.context, dict) else {},
                tool=name,
                status=status,
                detail=str(result or "")[:500],
            )
            low = name.lower()
            if status == "ok" and low in (
                "code_generation",
                "code-hygiene",
                "file_operations",
            ):
                state.context["_primary_skill_delivered"] = True
                prev = state.context.get("_followup_skills_done")
                if not isinstance(prev, list):
                    state.context["_followup_skills_done"] = []
        except Exception:
            logging.getLogger(__name__).debug(
                "plan_execute tool receipt skipped", exc_info=True
            )

    def _block_plan_finish(self, state: LoopState, reason: str) -> LoopState:
        state.context["error"] = reason
        state.context["_done_verify_last_reason"] = reason
        if (
            "require_review" in reason
            or "review_gate=" in reason
            or "follow-up skill" in reason
            or "not a review receipt" in reason
            or "not an autoreview receipt" in reason
        ):
            state.context["_require_review_incomplete"] = True
        state.current = LoopStateEnum.ERROR
        self._current_node = "finish"
        return state

    async def _finalize_plan_or_block(
        self, state: LoopState, *, source: str
    ) -> Optional[LoopState]:
        """Persist the agent row. Coding/review finalize crashes must not FINISHED."""
        ctx = state.context if isinstance(state.context, dict) else {}
        try:
            from core.harness.utils.execute_session import (
                finalize_agent_after_skill_delivery,
                resolve_bound_skill_ids,
            )

            await finalize_agent_after_skill_delivery(
                run_id=str(ctx.get("_run_id") or ctx.get("run_id") or ""),
                agent_id=str(ctx.get("_agent_id") or ""),
                output_text=str(ctx.get("output") or ""),
                trace_id=str(ctx.get("_trace_id") or ctx.get("trace_id") or ""),
                metadata_extra={
                    "finalize_source": source,
                    "user_task": str(ctx.get("_user_task") or "")[:8000],
                    "bound_skills": resolve_bound_skill_ids(state, getattr(self, "_skills", None)),
                    "coding_veto_exhausted": bool(ctx.get("_coding_veto_exhausted")),
                    "coding_veto_last_reason": str(ctx.get("_coding_veto_last_reason") or "")[:500],
                    "require_review_incomplete": bool(ctx.get("_require_review_incomplete")),
                    "done_verify_reason": str(
                        ctx.get("_done_verify_last_reason") or ctx.get("error") or ""
                    )[:500],
                },
            )
        except Exception:
            logging.getLogger(__name__).warning(
                "%s finalize failed run_id=%s",
                source,
                ctx.get("_run_id"),
                exc_info=True,
            )
            from core.harness.execution.execution_seal import is_coding_seal_context

            if is_coding_seal_context(ctx):
                return self._block_plan_finish(
                    state,
                    "done_verify: verify ring failed "
                    "(plan finalize exception; fail-closed for coding/review)",
                )
        return None

    async def step(self, state: LoopState) -> LoopState:

        """Execute Plan-Execute step。

        Args:
            state: state 参数。
        """

        state.step_count += 1

        

        if self._current_node == "plan":

            state = await self._plan(state)

        elif self._current_node == "execute":

            state = await self._execute(state)

        

        state.history.append({

            "step": state.step_count,

            "node": self._current_node,

            "state": state.current.value

        })

        

        return state



    async def _plan(self, state: LoopState) -> LoopState:

        """Planning phase - create execution plan"""

        state.current = LoopStateEnum.REASONING

        

        if self._model:

            if os.getenv("AIPLAT_ENABLE_PROMPT_ASSEMBLER", "true").lower() in ("1", "true", "yes", "y"):

                prompt = PromptAssembler().build_plan_execute_plan_messages(task=state.context.get("task", ""))

            else:

                from core.harness.utils.prompt_loader import _sync_resolve
                prompt = _sync_resolve("plan-execute-plan", task=state.context.get("task", ""))

            response = await sys_llm_generate(

                self._model,

                prompt,

                purpose="agent",

                                trace_context={

                                    "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),

                                    "run_id": state.context.get("_run_id") or state.context.get("run_id"),

                                    "parent_span_id": state.context.get("_current_step_span_id"),

                                    "purpose": "agent",

                                },

            )

            try:

                usage = getattr(response, "usage", None)

                if isinstance(usage, dict):

                    total = usage.get("total_tokens")

                    if total is None:

                        total = (usage.get("prompt_tokens") or 0) + (usage.get("completion_tokens") or 0)

                    state.used_tokens = float(getattr(state, "used_tokens", 0) or 0) + float(total or 0)

            except Exception as e:

                logging.warning(str(e), exc_info=True)

            

            # Parse plan (simplified)

            self._plan_steps = [

                {"step": i + 1, "action": line.strip().lstrip("0123456789. ").strip()}

                for i, line in enumerate(response.content.split("\n"))

                if line.strip() and not line.strip().startswith("#")

            ]

        

        state.context["plan"] = self._plan_steps

        self._current_node = "execute"

        state.current = LoopStateEnum.ACTING

        

        return state



    async def _execute(self, state: LoopState) -> LoopState:

        """Execution phase - execute plan steps with tool/skill support"""

        state.current = LoopStateEnum.ACTING

        

        current_step = state.context.get("current_step", 0)

        

        if current_step < len(self._plan_steps):

            step = self._plan_steps[current_step]

            action = step.get("action", "")

            state.context["current_step"] = current_step + 1

            

            # Pre-acting hook

            await self._trigger_hook(HookPhase.PRE_ACT, {"state": state, "step": step})

            

            step_result = None

            

            # Execute only when explicitly routed (avoid substring accidental dispatch)

            parsed_action = parse_action_call(action)

            if parsed_action and parsed_action.kind == "tool" and self._tools:

                for tool in self._tools:

                    tool_name = getattr(tool, "name", "")

                    if str(tool_name).strip().lower() == str(parsed_action.name).strip().lower():

                        try:

                            await self._trigger_hook(HookPhase.PRE_TOOL_USE, {"tool": tool_name, "tool_args": parsed_action.args, "format": parsed_action.format})

                            from core.harness.execution.completion_receipt import (
                                block_extra_repair_verify,
                                block_skipped_repair_write,
                            )

                            _blocked_verify = block_extra_repair_verify(
                                state.context, tool_name, parsed_action.args
                            )
                            if _blocked_verify:
                                step_result = f"Denied: {_blocked_verify}"
                                self._record_plan_step_receipt(
                                    state, tool=str(tool_name or ""), result=step_result
                                )
                                break
                            _blocked_write = block_skipped_repair_write(
                                state.context, tool_name, parsed_action.args
                            )
                            if _blocked_write:
                                step_result = f"Denied: {_blocked_write}"
                                self._record_plan_step_receipt(
                                    state, tool=str(tool_name or ""), result=step_result
                                )
                                break

                            result = await sys_tool_call(

                                tool,

                                parsed_action.args,

                                user_id=state.context.get("user_id", "system"),

                                session_id=state.context.get("session_id") or DomainRouter.default_session(),

                                trace_context={

                                    "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),

                                    "run_id": state.context.get("_run_id") or state.context.get("run_id"),

                                },

                            )
                            try:
                                from core.harness.execution.completion_receipt import (
                                    maybe_note_repair_fs_delta,
                                )

                                maybe_note_repair_fs_delta(state.context)
                            except Exception:
                                logging.getLogger(__name__).debug(
                                    "maybe_note_repair_fs_delta skipped", exc_info=True
                                )

                            step_result = result.output if hasattr(result, "output") else str(result)
                            self._record_plan_step_receipt(
                                state, tool=str(tool_name or ""), result=step_result
                            )

                            await self._trigger_hook(HookPhase.POST_TOOL_USE, {"tool": tool_name, "result": step_result, "format": parsed_action.format})

                            break

                        except Exception as e:

                            step_result = f"Tool error ({tool_name}): {e}"
                            self._record_plan_step_receipt(
                                state, tool=str(tool_name or ""), result=step_result
                            )



            if step_result is None and parsed_action and parsed_action.kind == "skill" and self._skills:

                for skill in self._skills:

                    skill_name = getattr(skill, "_config", None)

                    skill_name = skill_name.name if skill_name else getattr(skill, "name", "")

                    if str(skill_name).strip().lower() == str(parsed_action.name).strip().lower():

                        try:

                            from ...harness.interfaces import SkillContext

                            skill_context = SkillContext(

                                session_id=state.context.get("session_id", "loop"),

                                user_id=state.context.get("user_id", "system"),

                                variables=parsed_action.args,

                                tools=[t.name for t in self._tools if hasattr(t, "name")],

                            )

                            skill_call_args = dict(parsed_action.args) if isinstance(parsed_action.args, dict) else {}
                            skill_call_args = self._inject_user_task_into_skill_args(state, skill_call_args)
                            skill_call_args = self._inject_preferred_language_into_skill_args(
                                state, str(skill_name or ""), skill_call_args
                            )
                            from core.harness.utils.execute_session import resolve_bound_skill_ids
                            bound_ids = resolve_bound_skill_ids(state, self._skills)
                            if bound_ids:
                                skill_call_args["_bound_skill_ids"] = list(bound_ids)
                            skill_context.variables = skill_call_args

                            await self._trigger_hook(HookPhase.PRE_SKILL_USE, {"skill": skill_name, "skill_args": skill_call_args, "format": parsed_action.format})

                            from core.harness.execution.completion_receipt import block_extra_repair_verify

                            _blocked_verify = block_extra_repair_verify(
                                state.context, skill_name, skill_call_args
                            )
                            if _blocked_verify:
                                step_result = f"Denied: {_blocked_verify}"
                                self._record_plan_step_receipt(
                                    state, tool=str(skill_name or ""), result=step_result
                                )
                                break

                            result = await sys_skill_call(

                                skill,

                                skill_call_args,

                                context=skill_context,

                                user_id=skill_context.user_id,

                                session_id=skill_context.session_id,

                                trace_context={

                                    "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),

                                    "run_id": state.context.get("_run_id") or state.context.get("run_id"),

                                    "parent_span_id": state.context.get("_current_step_span_id"),

                                    "_bound_skill_ids": list(bound_ids),

                                },

                            )

                            step_result = result.output if hasattr(result, "output") else str(result)
                            self._record_plan_step_receipt(
                                state, tool=str(skill_name or ""), result=step_result
                            )

                            await self._trigger_hook(HookPhase.POST_SKILL_USE, {"skill": skill_name, "result": step_result, "format": parsed_action.format})

                            break

                        except Exception as e:

                            step_result = f"Skill error ({skill_name}): {e}"
                            self._record_plan_step_receipt(
                                state, tool=str(skill_name or ""), result=step_result
                            )

            

            # Fall back to model for this step

            if step_result is None and self._model:

                try:

                    if os.getenv("AIPLAT_ENABLE_PROMPT_ASSEMBLER", "true").lower() in ("1", "true", "yes", "y"):

                        prompt = PromptAssembler().build_plan_execute_step_messages(

                            action=action,

                            task=state.context.get("task", ""),

                        )

                    else:

                        prompt = f"Execute this step: {action}\nContext: {state.context.get('task', '')}"

                    response = await sys_llm_generate(

                        self._model,

                        prompt,

                        purpose="agent",

                                trace_context={

                                    "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),

                                    "run_id": state.context.get("_run_id") or state.context.get("run_id"),

                                    "parent_span_id": state.context.get("_current_step_span_id"),

                                    "purpose": "agent",

                                },

                    )

                    step_result = response.content
                    self._record_plan_step_receipt(
                        state, tool="llm_step", result=step_result
                    )

                except Exception as e:

                    step_result = f"Model error: {e}"
                    self._record_plan_step_receipt(
                        state, tool="llm_step", result=step_result
                    )

            

            if step_result is None:

                step_result = f"No handler for step: {action}"

            state.context[f"step_{current_step}_result"] = step_result

            state.context["action_result"] = step_result

            

            # Post-acting hook

            await self._trigger_hook(HookPhase.POST_ACT, {"state": state, "result": step_result})

            

            if current_step + 1 >= len(self._plan_steps):

                state.context["output"] = state.context.get("step_0_result", step_result)
                _pv = self._seal_plan_finish(state)
                if _pv:
                    return self._block_plan_finish(state, _pv)

                _fin_block = await self._finalize_plan_or_block(
                    state, source="plan_execute_finish"
                )
                if _fin_block is not None:
                    return _fin_block

                state.current = LoopStateEnum.FINISHED

                self._current_node = "finish"

        else:

            _empty_out = str(state.context.get("output") or "").strip()
            if _empty_out:
                state.context["output"] = _empty_out
            _pv_empty = self._seal_plan_finish(state)
            if _pv_empty:
                return self._block_plan_finish(state, _pv_empty)

            _fin_empty = await self._finalize_plan_or_block(
                state, source="plan_execute_empty_plan"
            )
            if _fin_empty is not None:
                return _fin_empty

            state.current = LoopStateEnum.FINISHED

            self._current_node = "finish"

        

        return state





