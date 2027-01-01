"""ReAct skill/tool 调度（从 _facade 迁出，Phase 2）。
职责：file syscall fallback、skill 参数注入、dispatch_skill/tool_call。
非目标：step 主循环、acceptance/done_verify、routing emit。
"""
from __future__ import annotations
import asyncio
import json
import logging
import os
import uuid
from typing import Any, Dict, List, Optional, Tuple
from core.harness.knowledge.domain_router import DomainRouter
from core.harness.interfaces.loop import LoopState, LoopStateEnum
from core.harness.syscalls import sys_skill_call, sys_tool_call
from core.harness.infrastructure.hooks import HookPhase
from .base import _extract_deny

class ReActDispatchMixin:
    """ReActLoop 的 skill/tool 调度 mixin。"""
    async def _try_file_syscall(self, tool_name: str, tool_args: dict, state: LoopState):
        """Dispatch file/code syscalls as a fallback when no registered tool matches."""
        name = str(tool_name).strip().lower()
        try:
            if name == "read" or name == "sys_file_read":
                from core.harness.syscalls.file import sys_file_read
                path = str((tool_args or {}).get("path", "") or (tool_args or {}).get("filePath", ""))
                result = await sys_file_read(path, trace_context={"source": "loop_fallback"})
                return json.dumps(result, ensure_ascii=False)
            elif name == "write" or name == "sys_file_write":
                from core.harness.execution.completion_receipt import block_skipped_repair_write
                from core.harness.syscalls.file import sys_file_write
                path = str((tool_args or {}).get("path", "") or (tool_args or {}).get("filePath", ""))
                content = str((tool_args or {}).get("content", ""))
                _blocked_write = block_skipped_repair_write(state.context, name, tool_args)
                if _blocked_write:
                    return f"Denied: {_blocked_write}"
                result = await sys_file_write(path, content, trace_context={"source": "loop_fallback"})
                return json.dumps(result, ensure_ascii=False)
            elif name == "edit" or name == "sys_file_edit":
                from core.harness.execution.completion_receipt import block_skipped_repair_write
                from core.harness.syscalls.file import sys_file_edit
                path = str((tool_args or {}).get("path", "") or (tool_args or {}).get("filePath", ""))
                old_str = str((tool_args or {}).get("old_string", "") or (tool_args or {}).get("oldString", ""))
                new_str = str((tool_args or {}).get("new_string", "") or (tool_args or {}).get("newString", ""))
                _blocked_write = block_skipped_repair_write(state.context, name, tool_args)
                if _blocked_write:
                    return f"Denied: {_blocked_write}"
                result = await sys_file_edit(path, old_str, new_str, trace_context={"source": "loop_fallback"})
                return json.dumps(result, ensure_ascii=False)
            elif name in ("glob", "sys_glob"):
                from core.harness.syscalls.code import sys_glob
                pattern = str((tool_args or {}).get("pattern", "") or (tool_args or {}).get("glob", ""))
                result = await sys_glob(pattern, trace_context={"source": "loop_fallback"})
                return json.dumps(result, ensure_ascii=False)
            elif name in ("grep", "codesearch", "sys_code_search", "search"):
                from core.harness.syscalls.code import sys_code_search
                pattern = str((tool_args or {}).get("pattern", "") or (tool_args or {}).get("query", ""))
                include = str((tool_args or {}).get("include", "") or (tool_args or {}).get("fileTypes", ""))
                result = await sys_code_search(pattern, include=include, trace_context={"source": "loop_fallback"})
                return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        return None

    @staticmethod
    def _inject_user_task_into_skill_args(state: LoopState, skill_args: Any) -> Dict[str, Any]:
        """Ensure skill_call carries the user PRD/task, not the skill's own description.
        Models often pass ``input=`` as the skill SOP blurb and drop the real user
        brief — quality gates then fail on constraints that the skill never saw.
        """
        from core.harness.utils.execute_session import skill_arg_payload_is_thin
        args: Dict[str, Any] = dict(skill_args) if isinstance(skill_args, dict) else {}
        user_task = str(state.context.get("_user_task") or "").strip()
        if not user_task:
            raw_task = str(state.context.get("task") or "").strip()
            if "## Task\n" in raw_task:
                user_task = raw_task.split("## Task\n", 1)[1].strip()
            else:
                user_task = raw_task
        if len(user_task) < 40:
            return args
        input_keys = ("input", "prd", "message", "user_requirement", "text", "content")
        used_key = next((k for k in input_keys if str(args.get(k) or "").strip()), None)
        if used_key is None:
            args["input"] = user_task
        elif skill_arg_payload_is_thin(str(args.get(used_key) or ""), user_task):
            args[used_key] = user_task
        return args
    @staticmethod
    def _inject_execute_payload_into_skill_args(
        state: LoopState, skill_args: Any
    ) -> Dict[str, Any]:
        """Copy structured execute JSON fields the model omitted from skill_call.
        Management execute sends ``{message, test_cases, ...}``. Models often call
        ``test_executor`` with only a short ``input=`` so the handler sees 0 cases
        (run-74a19d55326c) then the loop waits for a second DONE LLM that never starts.
        """
        args: Dict[str, Any] = dict(skill_args) if isinstance(skill_args, dict) else {}
        raw = state.context.get("_execute_input")
        if not isinstance(raw, dict):
            return args
        for key in (
            "test_cases",
            "agent_app",
            "frontend_pages",
            "prd",
            "project",
            "target_agent_id",
            "max_traces",
            "force",
        ):
            cur = args.get(key)
            if isinstance(cur, (list, dict)) and not cur:
                cur = None
            if cur not in (None, "", [], {}):
                continue
            val = raw.get(key)
            if val in (None, "", [], {}):
                continue
            args[key] = val
        return args
    @staticmethod
    def _inject_preferred_language_into_skill_args(
        state: LoopState,
        skill_name: str,
        skill_args: Any,
    ) -> Dict[str, Any]:
        """Fill ``language`` for code_generation from AGENT preferred_language.
        Priority: language named in user task → agent ``_preferred_language`` →
        explicit skill arg (model) → leave unset (skill schema default).
        Model args are lowest because the schema default is often ``python`` and
        local models echo it even for FE agents (preferred_language must win).
        Config-driven; never keys off agent_id.
        """
        args: Dict[str, Any] = dict(skill_args) if isinstance(skill_args, dict) else {}
        name = str(skill_name or "").strip().lower().replace("-", "_")
        if name not in ("code_generation",):
            return args
        user_task = str(state.context.get("_user_task") or "").strip()
        if not user_task:
            raw_task = str(state.context.get("task") or "").strip()
            if "## Task\n" in raw_task:
                user_task = raw_task.split("## Task\n", 1)[1].strip()
            else:
                user_task = raw_task
        chosen = ""
        try:
            from core.management.execution_quality_review import (
                _detect_requested_code_language,
            )
            req = _detect_requested_code_language(user_task)
            if req:
                chosen = str(req).strip().lower()
        except Exception:
            logging.getLogger(__name__).debug(
                "preferred_language task detect skipped", exc_info=True
            )
        if not chosen:
            pref = str(state.context.get("_preferred_language") or "").strip().lower()
            if pref:
                chosen = pref
        if not chosen:
            chosen = str(args.get("language") or "").strip().lower()
        if chosen:
            args["language"] = chosen
            # Prevent code_generation from silently adopting a mismatched body language.
            args["_language_locked"] = True
        return args
    @staticmethod
    def _primary_skill_text(state: LoopState) -> str:
        """Primary skill body even when skill_delivery is not once (qa / conversational)."""
        raw = state.context.get("_primary_skill_output")
        try:
            from core.harness.utils.inline_autoreview_workspace import (
                coerce_inline_delivery_text,
            )
            body = coerce_inline_delivery_text(raw).split("[DELIVERY]", 1)[0].strip()
        except Exception:
            body = str(raw or "").split("[DELIVERY]", 1)[0].strip()
        if not body.strip():
            return ""
        # Drop the soft "already delivered" wrapper if present
        if body.startswith("[skill_delivery=once]"):
            parts = body.split("\n\n", 1)
            body = parts[1].strip() if len(parts) > 1 else body
        return body if len(body) >= 40 else ""
    @staticmethod
    def _skill_delivery_body(state: LoopState) -> str:
        """Alias used by observe/auto_done — must exist or skill_delivery=once AttributeError hangs step_1."""
        # Phase 2: method lives on this mixin (not bare ReActLoop — NameError at runtime)
        return ReActDispatchMixin._primary_skill_text(state)
    async def _close_leftover_running_syscalls(
        self, state: LoopState, *, status: str = "ok", error: str = ""
    ) -> None:
        """Flip leftover running syscall rows after the loop already declared done."""
        import asyncio as _aio_close
        try:
            from core.services.execution_store import get_execution_store
            rid = str(state.context.get("_run_id") or "")
            store = get_execution_store()
            if not rid or not hasattr(store, "close_running_syscall_events"):
                return
            await _aio_close.wait_for(
                store.close_running_syscall_events(
                    rid,
                    status=status,
                    error=error or None,
                ),
                timeout=3.0,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "close leftover syscalls skipped", exc_info=True
            )
    async def _eager_finalize_agent_row(
        self, state: LoopState, *, output_text: str, source: str
    ) -> bool:
        """Upsert Agent row + seal RunGraph before POST_LOOP can hang the UI on running."""
        # Close stepped + legacy pre-LLM prep before QR/store can stall.
        # Open id is ``{run}:pre_llm_prep:{step}``; a legacy-only close leaves
        # the canvas card running (qa_agent run-124d89d5ef3f).
        # Must be bounded: an un-timed SQLite lock here never reaches upsert.
        try:
            import asyncio as _aio_prep_ef
            rid_prep = str(state.context.get("_run_id") or "")
            if rid_prep:
                from core.harness.utils.execute_session import emit_pre_llm_prep_close
                from core.services.execution_store import get_execution_store as _ges_ef
                await _aio_prep_ef.wait_for(
                    emit_pre_llm_prep_close(
                        _ges_ef(),
                        rid_prep,
                        status="ok",
                        step_count=state.step_count,
                        parent_span_id=str(state.context.get("_current_step_span_id") or ""),
                        reason=f"eager_finalize:{source}",
                    ),
                    timeout=2.0,
                )
        except Exception:
            logging.getLogger(__name__).debug(
                "eager finalize pre_llm_prep close skipped", exc_info=True
            )
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import maybe_record_online_sample
            maybe_record_online_sample(state.context)
        except Exception:
            logging.getLogger(__name__).debug("online eval sample skipped", exc_info=True)
        if state.context.get("_agent_row_finalized"):
            return True
        body = str(output_text or "").strip()
        if len(body) < 20:
            return False
        try:
            import asyncio as _aio_fin
            from core.harness.utils.execute_session import (
                finalize_agent_after_skill_delivery,
            )
            ok = await _aio_fin.wait_for(
                finalize_agent_after_skill_delivery(
                    run_id=str(state.context.get("_run_id") or ""),
                    agent_id=str(state.context.get("_agent_id") or ""),
                    output_text=body,
                    trace_id=str(
                        state.context.get("_trace_id")
                        or state.context.get("trace_id")
                        or ""
                    ),
                    metadata_extra={
                        "finalize_source": source,
                        "user_task": str(state.context.get("_user_task") or "")[:8000],
                        "bound_skills": list(self._resolved_bound_skill_ids(state)),
                        "coding_veto_exhausted": bool(state.context.get("_coding_veto_exhausted")),
                        "coding_veto_last_reason": str(
                            state.context.get("_coding_veto_last_reason") or ""
                        )[:500],
                        "require_review_incomplete": bool(
                            state.context.get("_require_review_incomplete")
                        ),
                        "force_failed_status": str(
                            state.context.get("_force_failed_status") or ""
                        ).strip(),
                        "done_verify_reason": str(
                            state.context.get("_done_verify_last_reason")
                            or state.context.get("error")
                            or ""
                        )[:500],
                    },
                ),
                timeout=12.0,
            )
            if ok:
                state.context["_agent_row_finalized"] = True
            return bool(ok)
        except Exception:
            logging.getLogger(__name__).warning(
                "%s eager finalize failed run_id=%s",
                source,
                state.context.get("_run_id"),
                exc_info=True,
            )
            from core.harness.execution.execution_seal import is_coding_seal_context
            ctx = state.context if isinstance(state.context, dict) else {}
            if is_coding_seal_context(ctx) and not str(ctx.get("error") or "").startswith(
                "done_verify:"
            ):
                ctx["_finalize_hard_fail"] = True
                ctx["error"] = (
                    "done_verify: verify ring failed "
                    "(react finalize exception; fail-closed for coding/review)"
                )
                ctx["_done_verify_last_reason"] = ctx["error"]
            return False
    def _commit_react_finish(self, state: LoopState) -> LoopState:
        """FINISHED only when coding finalize did not crash and no forced failure."""
        ctx = state.context if isinstance(state.context, dict) else {}
        from core.harness.execution.execution_seal import settle_repair_prediction
        settle_repair_prediction(ctx, blocked=False)
        pred = ctx.get("_prediction_receipt")
        if isinstance(pred, dict) and pred.get("actual_pass") is False:
            if not ctx.get("error"):
                ctx["error"] = "prediction_receipt_actual_fail"
            state.current = LoopStateEnum.ERROR
            return state
        if ctx.get("_finalize_hard_fail"):
            state.current = LoopStateEnum.ERROR
            return state
        force = str(ctx.get("_force_failed_status") or "").strip().lower()
        if force in ("timeout", "failed", "error", "cancelled", "canceled"):
            if not ctx.get("error"):
                ctx["error"] = f"forced_{force}"
            state.current = LoopStateEnum.ERROR
            return state
        state.current = LoopStateEnum.FINISHED
        return state
    @staticmethod
    def _format_structured_skill_observation(payload: Dict[str, Any]) -> str:
        """Compress honesty/summary skill maps into short Observation text.
        Why English markers: §78b forbids CJK string literals in harness/execution;
        product Chinese copy stays in apps handlers via the ``text`` field.
        Args:
            payload: Structured skill map (sparse/honesty/summary shape).
        """
        lines = ["[Skill result]"]
        # Why first: honesty before summary so Observation is not treated as a button catalog.
        if payload.get("honesty"):
            lines.append(str(payload["honesty"]))
        if payload.get("summary"):
            lines.append(str(payload["summary"]))
        if payload.get("suggestions"):
            lines.append(
                "Suggestions: "
                + "; ".join(str(x) for x in list(payload["suggestions"])[:5])
            )
        if payload.get("anti_patterns"):
            lines.append(
                "Anti-patterns: "
                + "; ".join(str(x) for x in list(payload["anti_patterns"])[:4])
            )
        if payload.get("ok") is False and payload.get("summary"):
            lines.append(str(payload.get("summary")))
        return "\n".join(lines)
    @staticmethod
    def _coerce_skill_observation_text(output: Any) -> Any:
        """Prefer handler ``text``; else compress map dicts — never dump full JSON.
        Args:
            output: Skill/Tool result.output.
        Returns:
            ``text`` when present; locally formatted sparse/honesty maps; else unchanged.
        """
        if not isinstance(output, dict):
            return output
        txt = output.get("text")
        if isinstance(txt, str) and txt.strip():
            return txt.strip()
        # Why: no harness→apps import; legacy handlers that return raw maps still need a short Observation.
        if "sparse" in output and (
            "buttons" in output or "anti_patterns" in output or "honesty" in output
        ):
            formatted = ReActDispatchMixin._format_structured_skill_observation(output)
            if formatted.strip() and formatted.strip() != "[Skill result]":
                return formatted.strip()
        nested = output.get("analysis")
        if isinstance(nested, dict) and (
            "sparse" in nested or "buttons" in nested or "honesty" in nested
        ):
            formatted = ReActDispatchMixin._format_structured_skill_observation(nested)
            if formatted.strip() and formatted.strip() != "[Skill result]":
                return formatted.strip()
        return output

    async def _dispatch_skill_call(
        self, state: LoopState, parsed: Any, routing_decision_id: str
    ) -> str:
        skill_name = parsed.name
        skill_args = parsed.args if isinstance(getattr(parsed, "args", None), dict) else {}
        skill_args = self._inject_user_task_into_skill_args(state, skill_args)
        skill_args = self._inject_execute_payload_into_skill_args(state, skill_args)
        skill_args = self._inject_preferred_language_into_skill_args(
            state, str(skill_name or ""), skill_args
        )
        # Pass Agent required_skills so PolicyGate can waive second HITL.
        skill_args = dict(skill_args) if isinstance(skill_args, dict) else {}
        # 为什么：顾问已把 DOM/pageData 放进 AgentContext.variables；模型常漏传，
        # 析页等 Skill 须能读到结构化 page_map，禁止只靠可截断文本。
        for _k in ("page_data", "page_map"):
            _cur = skill_args.get(_k)
            _empty = _cur is None or _cur == "" or _cur == {}
            _from_ctx = state.context.get(_k) if isinstance(state.context, dict) else None
            if _empty and _from_ctx not in (None, "", {}):
                skill_args[_k] = _from_ctx
        bound = self._resolved_bound_skill_ids(state)
        if bound:
            skill_args["_bound_skill_ids"] = list(bound)
        # Coding follow-up: stock engine autoreview only speaks load_diff(target).
        # Materialize ## FILE body into a temp worktree; pass path via skill param
        # ``_git_work_tree`` (never mutate process-global GIT_* across LLM await).
        inline_for_ar = ""
        if str(skill_name or "").strip().lower() == "autoreview":
            if not str(skill_args.get("target") or "").strip():
                skill_args["target"] = "diff"
            body = self._skill_delivery_body(state)
            if not body:
                try:
                    from core.harness.utils.inline_autoreview_workspace import (
                        coerce_inline_delivery_text,
                    )
                    body = coerce_inline_delivery_text(
                        state.context.get("_primary_skill_output")
                    ).split("[DELIVERY]", 1)[0].strip()
                except Exception:
                    body = str(state.context.get("_primary_skill_output") or "").split(
                        "[DELIVERY]", 1
                    )[0].strip()
            inline_for_ar = str(
                skill_args.pop("inline_code", "") or skill_args.pop("code", "") or ""
            ).strip()
            if not inline_for_ar and body and ("## FILE" in body or "```" in body):
                inline_for_ar = body[:80000]
        state.context["skill_call"] = {"skill": skill_name, "args": skill_args, "format": parsed.format}
        prof = "off"
        for skill in self._skills:
            name = ""
            if hasattr(skill, "name"):
                name = str(getattr(skill, "name", "") or "")
            elif hasattr(skill, "_config") and getattr(skill, "_config", None) is not None:
                name = str(getattr(skill._config, "name", "") or "")
            if name.strip().lower() == skill_name.strip().lower():
                prof = self._coding_policy_profile_for_skill(skill, state)
                state.context["_coding_policy_profile"] = prof
                await self._emit_routing_decision(state, routing_decision_id, "skill", str(skill_name))
                # Observability + PRE_SKILL_USE must not run on the skill hot path.
                # wait_for cannot interrupt a sync list_skills / hook (test_executor
                # run-e6d421dfd25e: routing_decision then 4min with no skill_route).
                import asyncio as _aio_pre_sk
                top: list = []
                async def _pre_skill_obs() -> None:
                    try:
                        snap = await self._emit_skill_candidates_snapshot(
                            state, routing_decision_id, "skill", str(skill_name)
                        )
                        await self._emit_routing_strict_eval(
                            state, routing_decision_id, "skill", str(skill_name), snap
                        )
                        await self._trigger_hook(
                            HookPhase.PRE_SKILL_USE,
                            {"skill": skill_name, "skill_args": skill_args, "format": parsed.format},
                        )
                    except Exception:
                        logging.getLogger(__name__).debug(
                            "pre-skill observability/hook skipped", exc_info=True
                        )
                try:
                    _aio_pre_sk.ensure_future(_pre_skill_obs())
                except Exception:
                    logging.getLogger(__name__).debug(
                        "pre-skill observability schedule skipped", exc_info=True
                    )
                from ...interfaces import SkillContext
                try:
                    skill_context = SkillContext(
                        session_id=state.context.get("session_id") or DomainRouter.default_session(),
                        user_id=state.context.get("user_id", "system"),
                        variables=skill_args,
                    )
                    _run_id = state.context.get("_run_id")
                    _step_span = state.context.get("_current_step_span_id")
                    if isinstance(skill_context.variables, dict):
                        if _run_id:
                            skill_context.variables["_run_id"] = _run_id
                        if _step_span:
                            skill_context.variables["_parent_span_id"] = _step_span
                        # 为什么：嵌套 Skill LLM 经 skill_nested_llm_trace 读 variables 挂 stage_tokens
                        _ps = state.context.get("_pipeline_state") or state.context.get("pipeline_state")
                        if isinstance(_ps, dict):
                            skill_context.variables["_pipeline_state"] = _ps
                    _skill_timeout = None
                    try:
                        _cfg_to = getattr(skill, "_config", None)
                        _meta_to = getattr(_cfg_to, "metadata", None) if _cfg_to else None
                        if isinstance(_meta_to, dict) and _meta_to.get("timeout") is not None:
                            _skill_timeout = float(_meta_to.get("timeout"))
                    except Exception:
                        _skill_timeout = None
                    async def _do_skill_call():
                        _tc = {
                            "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),
                            "run_id": state.context.get("_run_id") or state.context.get("run_id"),
                            "parent_span_id": _step_span,
                            "tenant_id": state.context.get("tenant_id"),
                            "routing_decision_id": routing_decision_id,
                            "coding_policy_profile": prof,
                            "routing_candidates_emitted": True,
                            "_bound_skill_ids": list(bound),
                        }
                        try:
                            from core.harness.utils.execute_session import (
                                attach_pipeline_state_to_trace,
                            )

                            attach_pipeline_state_to_trace(_tc, state)
                        except Exception:
                            logging.getLogger(__name__).debug(
                                "attach_pipeline_state_to_trace skipped",
                                exc_info=True,
                            )
                        return await sys_skill_call(
                            skill, skill_args, context=skill_context,
                            user_id=skill_context.user_id, session_id=skill_context.session_id,
                            timeout_seconds=_skill_timeout,
                            trace_context=_tc,
                        )
                    from core.harness.execution.completion_receipt import block_extra_repair_verify
                    _blocked_verify = block_extra_repair_verify(
                        state.context, skill_name, skill_args
                    )
                    if _blocked_verify:
                        return f"Denied: {_blocked_verify}"
                    if inline_for_ar:
                        from types import SimpleNamespace
                        from core.harness.utils.inline_autoreview_workspace import (
                            autoreview_git_env_for_inline,
                            staged_inline_worktree,
                        )
                        # Explicit worktree path only — never GIT_* + ambient cwd.
                        with staged_inline_worktree(inline_for_ar) as _ar_wt:
                            if _ar_wt is None:
                                result = SimpleNamespace(
                                    success=True,
                                    error=None,
                                    output=(
                                        "No changes to review "
                                        "(inline git staging produced empty diff)."
                                    ),
                                    metadata={"inline_staging": "empty"},
                                )
                            else:
                                skill_args["_git_work_tree"] = _ar_wt
                                skill_args["_require_git_work_tree"] = True
                                if isinstance(skill_context.variables, dict):
                                    skill_context.variables["_git_work_tree"] = _ar_wt
                                    skill_context.variables["_require_git_work_tree"] = True
                                result = await _do_skill_call()
                    else:
                        result = await _do_skill_call()
                    if getattr(result, "error", None) == "approval_required":
                        state.context["error"] = "approval_required"
                        state.context["approval"] = getattr(result, "metadata", {}) or {}
                        _sn = str(skill_name or "").strip()
                        _follow_ids = {"autoreview", "code_review", "code-hygiene"}
                        _dv_ar = (
                            state.context.get("_done_verify")
                            if isinstance(state.context.get("_done_verify"), dict)
                            else {}
                        )
                        _hard_review = bool(_dv_ar.get("require_review"))
                        if _sn in _follow_ids:
                            # HITL on review is never a receipt (hard or soft).
                            # Do not append `_followup_skills_done` — that greenwashed
                            # soft review_gate when orphan skip_qr skipped QR.
                            state.context["_require_review_incomplete"] = True
                            _ar_reason = (
                                f"done_verify: require_review — `{_sn}` "
                                "approval_required is not a review receipt"
                                if _hard_review
                                else (
                                    f"done_verify: review_gate follow-up `{_sn}` "
                                    "approval_required is not a review receipt"
                                )
                            )
                            state.context["_done_verify_last_reason"] = _ar_reason
                            if (
                                _hard_review
                                or str(state.context.get("_skill_delivery") or "").lower()
                                == "once"
                            ):
                                # Avoid nested HITL hang on coding once / require_review.
                                state.metadata["pause_requested"] = False
                                result_output = (
                                    f"Follow-up `{_sn}` returned approval_required. "
                                    "Not a review receipt — sealing blocked."
                                )
                            else:
                                state.metadata["pause_requested"] = True
                                result_output = "Approval required"
                        else:
                            state.metadata["pause_requested"] = True
                            result_output = "Approval required"
                    elif getattr(result, "error", None) == "policy_denied":
                        state.context["error"] = "policy_denied"
                        state.context["policy"] = getattr(result, "metadata", {}) or {}
                        state.metadata["pause_requested"] = True
                        result_output = "POLICY_DENIED"
                    # Phase 22 G4: Step-by-step confirmation mode
                    elif os.getenv("AIPLAT_STEP_CONFIRM_ENABLED", "").lower() in ("true", "1", "yes"):
                        state.metadata["pause_requested"] = True
                        state.metadata["step_confirm_tool"] = tool_name
                        result_output = f"[STEP CONFIRM] Tool '{tool_name}' requires human confirmation"
                    else:
                        # Surface failure so ReAct does not treat a rejected payload
                        # (e.g. architecture_lone_api) as a successful Observation.
                        if (not bool(getattr(result, "success", True))) or getattr(result, "error", None):
                            err = str(getattr(result, "error", None) or "skill_failed")
                            out = getattr(result, "output", None)
                            result_output = (
                                f"Skill error: {err}\n"
                                f"Rejected output (do not treat as final answer):\n"
                                f"{str(out)[:4000]}"
                            )
                        else:
                            result_output = result.output if hasattr(result, 'output') else str(result)
                            # 为什么：analyze_page 等 handler 把可读答文放 text；旧 handler 仍整包 dump → 须再压短文
                            result_output = self._coerce_skill_observation_text(result_output)
                except Exception as e:
                    result_output = f"Skill error: {e}"
                try:
                    st = "success" if getattr(result, "success", False) else "failed"
                    await self._emit_routing_explain(state, routing_decision_id, "skill", str(skill_name), top, st, str(getattr(result, "error", "") or ""))
                except Exception as e:
                    logging.warning(str(e), exc_info=True)
                await self._trigger_hook(HookPhase.POST_SKILL_USE, {"skill": skill_name, "result": result_output, "format": parsed.format})
                # Config-driven single delivery: remember success so next reason must DONE
                try:
                    ok = True
                    _res = locals().get("result")
                    if _res is not None:
                        ok = bool(getattr(_res, "success", True)) and not getattr(_res, "error", None)
                    out_s = str(result_output or "")
                    if out_s.startswith("Skill error:") or out_s.startswith("Denied:"):
                        ok = False
                    if out_s.startswith("skipped:"):
                        ok = False
                    _skip_meta = getattr(_res, "metadata", None) if _res is not None else None
                    if isinstance(_skip_meta, dict) and _skip_meta.get("skipped"):
                        ok = False
                    # Strip prior DELIVERY footer when measuring length
                    body = out_s.split("[DELIVERY]", 1)[0].strip()
                    # Thin / clarify stubs must not count as skill_delivery=once success.
                    # Only coding skills: a test_executor JSON report is not a code stub
                    # (run-74a19d55326c: report written, _primary_skill_delivered never set).
                    _skn = str(skill_name or "").strip().lower().replace("-", "_")
                    if ok and _skn in {
                        "code_generation",
                        "code_hygiene",
                        "file_operations",
                    }:
                        try:
                            from core.management.execution_quality_review import (
                                is_non_deliverable_coding_output,
                                _text_blob,
                            )
                            _raw_out = getattr(result, "output", None) if locals().get("result") is not None else None
                            _blob = _text_blob(_raw_out) if _raw_out is not None else body
                            _in = str(state.context.get("_user_task") or "").strip()
                            if is_non_deliverable_coding_output(
                                input_text=_in,
                                output_text=_blob or body,
                                raw_out=_raw_out if isinstance(_raw_out, dict) else {"text": _blob or body},
                                hints=" ".join(self._resolved_bound_skill_ids(state)),
                                scope="skill",
                            ):
                                ok = False
                        except Exception:
                            logging.getLogger(__name__).debug(
                                "thin_code_stub delivery guard skipped", exc_info=True
                            )
                    if ok and len(body) >= 40:
                        state.context["_primary_skill_delivered"] = str(skill_name)
                        try:
                            from core.harness.utils.inline_autoreview_workspace import (
                                coerce_inline_delivery_text,
                            )
                            _coerced = coerce_inline_delivery_text(
                                getattr(result, "output", None)
                                if locals().get("result") is not None
                                else out_s
                            )
                            state.context["_primary_skill_output"] = (
                                (_coerced.split("[DELIVERY]", 1)[0].strip() or out_s)
                                if _coerced.strip()
                                else out_s
                            )
                        except Exception:
                            state.context["_primary_skill_output"] = out_s
                        _follow_ids = {"autoreview", "code_review", "code-hygiene"}
                        if str(skill_name).strip() in _follow_ids:
                            _res_meta = (
                                getattr(result, "metadata", None)
                                if locals().get("result") is not None
                                else None
                            )
                            _empty_review = (
                                isinstance(_res_meta, dict)
                                and _res_meta.get("inline_staging") == "empty"
                            )
                            _dv_ok = (
                                state.context.get("_done_verify")
                                if isinstance(state.context.get("_done_verify"), dict)
                                else {}
                            )
                            if _empty_review:
                                # Empty inline staging is never a review receipt
                                # (hard require_review or soft review_gate).
                                state.context["_require_review_incomplete"] = True
                                state.context["_done_verify_last_reason"] = (
                                    "done_verify: require_review — empty diff is not "
                                    "an autoreview receipt"
                                    if _dv_ok.get("require_review")
                                    else (
                                        "done_verify: empty diff is not "
                                        "an autoreview receipt"
                                    )
                                )
                            else:
                                prev = state.context.get("_followup_skills_done") or []
                                if not isinstance(prev, list):
                                    prev = []
                                if str(skill_name) not in prev:
                                    state.context["_followup_skills_done"] = [
                                        *prev,
                                        str(skill_name),
                                    ]
                        if str(state.context.get("_skill_delivery") or "").lower() == "once":
                            nxt = self._pending_coding_followup(state)
                            if nxt and str(skill_name).strip() not in _follow_ids:
                                result_output = (
                                    f"{out_s}\n\n"
                                    f"[DELIVERY] Skill `{skill_name}` succeeded. "
                                    f"Next call `{nxt}` on the generated files, then DONE. "
                                    f"Do not re-call `{skill_name}`."
                                )
                            else:
                                result_output = (
                                f"{out_s}\n\n"
                                f"[DELIVERY] Skill `{skill_name}` succeeded. "
                                f"Next response MUST be {{\"type\":\"done\",\"answer\":...}} "
                                f"or DONE: summarizing this output. Do not re-call the same skill."
                            )
                except Exception:
                    logging.getLogger(__name__).debug("skill_delivery mark failed", exc_info=True)
                return str(result_output)
        return f"Skill not found: {skill_name}"

    async def _dispatch_tool_call(
        self, state: LoopState, parsed: Any, routing_decision_id: str
    ) -> str:
        tool_name = parsed.name
        tool_args = parsed.args
        state.context["tool_call"] = {"tool": tool_name, "args": tool_args, "format": parsed.format}
        state.context["_coding_policy_profile"] = "karpathy_v1"
        await self._emit_routing_decision(state, routing_decision_id, "tool", str(tool_name))
        top = await self._emit_skill_candidates_snapshot(state, routing_decision_id, "tool", str(tool_name))
        await self._emit_routing_strict_eval(state, routing_decision_id, "tool", str(tool_name), top)
        await self._emit_routing_explain(state, routing_decision_id, "tool", str(tool_name), top, "tool_selected", "")
        for tool in self._tools:
            if str(getattr(tool, 'name', '')).strip().lower() == str(tool_name).strip().lower():
                approval_results = await self._trigger_hook(
                    HookPhase.PRE_APPROVAL_CHECK,
                    {"tool_name": tool_name, "tool_args": tool_args, "context": state.context},
                )
                deny = _extract_deny(approval_results)
                if deny:
                    await self._trigger_hook(HookPhase.POST_APPROVAL_CHECK, {"tool_name": tool_name, "allowed": False, "reason": deny.get("reason")})
                    return f"Denied: {deny.get('reason', 'approval denied')}"
                self._approval_check(tool_name, state.context)
                await self._trigger_hook(HookPhase.PRE_TOOL_USE, {"tool_name": tool_name, "tool_args": tool_args, "format": parsed.format})
                try:
                    approval_meta = state.context.get("approval") if isinstance(state.context.get("approval"), dict) else {}
                    approval_req_id = approval_meta.get("approval_request_id")
                    if approval_req_id:
                        try:
                            tool_args = dict(tool_args or {})
                            tool_args["_approval_request_id"] = approval_req_id
                        except Exception as e:
                            logging.warning(str(e), exc_info=True)
                    from core.harness.execution.completion_receipt import (
                        block_extra_repair_verify,
                        block_skipped_repair_write,
                    )
                    _blocked_verify = block_extra_repair_verify(state.context, tool_name, tool_args)
                    if _blocked_verify:
                        return f"Denied: {_blocked_verify}"
                    _blocked_write = block_skipped_repair_write(state.context, tool_name, tool_args)
                    if _blocked_write:
                        return f"Denied: {_blocked_write}"
                    result = await sys_tool_call(
                        tool, tool_args,
                        user_id=state.context.get("user_id", "system"),
                        session_id=state.context.get("session_id") or DomainRouter.default_session(),
                        trace_context={
                            "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),
                            "run_id": state.context.get("_run_id") or state.context.get("run_id"),
                            "parent_span_id": state.context.get("_current_step_span_id"),
                            "tenant_id": state.context.get("tenant_id"),
                            "routing_decision_id": routing_decision_id,
                            "coding_policy_profile": str(state.context.get("_coding_policy_profile") or "off"),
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
                    if getattr(result, "error", None) == "approval_required":
                        state.context["error"] = "approval_required"
                        state.context["approval"] = getattr(result, "metadata", {}) or {}
                        state.metadata["pause_requested"] = True
                        result_output = "Approval required"
                        ok = False
                    elif getattr(result, "error", None) == "policy_denied":
                        state.context["error"] = "policy_denied"
                        state.context["policy"] = getattr(result, "metadata", {}) or {}
                        denied_count = int(state.metadata.get("policy_denied", 0) or 0) + 1
                        state.metadata["policy_denied"] = denied_count
                        auto_retry = os.getenv("AIPLAT_POLICY_DENIED_AUTO_RETRY", "true").lower() in ("1", "true", "yes", "y")
                        max_denied = int(os.getenv("AIPLAT_POLICY_DENIED_MAX_AUTO_RETRY", "3") or "3")
                        meta0 = getattr(result, "metadata", {}) or {}
                        approval_id = meta0.get("approval_request_id")
                        reason = str(meta0.get("reason") or meta0.get("error_code") or "policy_denied")
                        result_output = (
                            "POLICY_DENIED: tool call rejected by policy.\n"
                            f"- tool: {tool_name}\n"
                            f"- reason: {reason}\n"
                            + (f"- approval_request_id: {approval_id}\n" if approval_id else "")
                            + "\nOptional retry strategies (choose one):\n"
                            "1) Switch to safer read-only tools (Read/Grep/Glob) to gather info first.\n"
                            "2) Narrow the scope / adjust params (e.g. read a single file, avoid write/execute).\n"
                            "3) Search tools via tool_search: {\"tool\":\"tool_search\",\"args\":{\"query\":\"read\"}}.\n"
                            "4) If a high-risk operation is truly needed, go through the approval flow (if approval_request_id is returned).\n"
                        )
                        if (not auto_retry) or denied_count >= max_denied:
                            state.metadata["pause_requested"] = True
                        ok = False
                    else:
                        result_output = result.output if hasattr(result, 'output') else str(result)
                        result_output = self._coerce_skill_observation_text(result_output)
                        ok = bool(getattr(result, "success", True))
                        if not ok:
                            # P0-2: surface structured error diagnostics so the LLM can
                            # reason about self-healing (Hermes Layer 2), not just see a
                            # bare error string.
                            diag = []
                            etype = getattr(result, "error_type", None)
                            ecode = getattr(result, "exit_code", None)
                            estderr = getattr(result, "stderr", None)
                            ehint = getattr(result, "recovery_hint", None)
                            if etype:
                                diag.append(f"error_type={etype}")
                            if ecode is not None:
                                diag.append(f"exit_code={ecode}")
                            if estderr:
                                diag.append(f"stderr={str(estderr)[:300]}")
                            if ehint:
                                diag.append(f"recovery_hint={ehint}")
                            if diag:
                                result_output = f"{result_output}\n[DIAGNOSTICS] " + " | ".join(diag)
                except Exception as e:
                    result_output = f"Tool error: {e}"
                    ok = False
                    result = None
                try:
                    if result is not None and getattr(result, "error", None) == "approval_required":
                        st = "approval_required"
                    elif result is not None and getattr(result, "error", None) == "policy_denied":
                        st = "policy_denied"
                    else:
                        st = "success" if ok else "failed"
                    await self._emit_routing_explain(
                        state,
                        routing_decision_id,
                        "tool",
                        str(tool_name),
                        top,
                        st,
                        str((getattr(result, "error", None) or "") if result is not None else ""),
                    )
                except Exception as e:
                    logging.warning(str(e), exc_info=True)
                state.metadata["tool_calls"] = int(state.metadata.get("tool_calls", 0) or 0) + 1
                if not ok:
                    state.metadata["tool_failures"] = int(state.metadata.get("tool_failures", 0) or 0) + 1
                await self._trigger_hook(HookPhase.POST_TOOL_USE, {"tool_name": tool_name, "result": result_output, "format": parsed.format})
                await self._trigger_hook(HookPhase.POST_APPROVAL_CHECK, {"tool_name": tool_name, "allowed": True})
                # Encode tool call as structured message in trajectory
                tool_use_id = uuid.uuid4().hex
                msg_list = state.context.setdefault("messages", [])
                msg_list.append({"role": "assistant", "content": json.dumps({
                    "type": "tool_use", "id": tool_use_id, "name": str(tool_name),
                    "input": str(tool_args)[:500] if tool_args else {},
                }, ensure_ascii=False)})

                raw_output = str(result_output)
                display_output = raw_output
                offloaded = False
                try:
                    from core.harness.execution.context_offload import maybe_offload_text
                    display_output, off_path = maybe_offload_text(
                        state.context,
                        label=str(tool_name or "tool"),
                        text=raw_output,
                        tool_use_id=str(tool_use_id or ""),
                    )
                    offloaded = bool(off_path)
                except Exception:
                    logging.getLogger(__name__).debug("tool result offload skipped", exc_info=True)
                    display_output = raw_output
                if not offloaded and len(raw_output) > 2000:
                    head = raw_output[:1000]
                    tail = raw_output[-1000:] if len(raw_output) > 1000 else ""
                    display_output = (
                        f"[Tool Result: {tool_name} ({tool_use_id})\n"
                        f"First 1K: {head}\n"
                        f"-- content too long ({len(raw_output)} chars), truncated --\n"
                        f"Last 1K: {tail}\n"
                        f"summary generating... use sys_read_scratchpad({tool_use_id}) to get the full smart summary]"
                    )
                    scratchpad = state.context.setdefault("_scratchpad", {})
                    asyncio.create_task(
                        _background_tool_summarize(tool_use_id, str(tool_name), raw_output, scratchpad)
                    )

                msg_list.append({"role": "user", "content": json.dumps({
                    "type": "tool_result", "tool_use_id": tool_use_id, "name": str(tool_name),
                    "success": ok, "output": display_output,
                }, ensure_ascii=False)})
                return str(result_output)
        # ---- MCP lazy-load: try on-demand discovery before giving up ----
        try:
            from core.harness.integration import get_mcp_runtime, get_tool_registry
            rt = get_mcp_runtime()
            if hasattr(rt, '_registered') and rt._registered:
                tr = get_tool_registry()
                found = await rt.search_and_register(str(tool_name), tr)
                if found:
                    for tool in self._tools:
                        if str(getattr(tool, 'name', '')).strip().lower() == str(found).strip().lower():
                            from core.harness.execution.completion_receipt import (
                                block_extra_repair_verify,
                                block_skipped_repair_write,
                            )
                            _blocked_verify = block_extra_repair_verify(state.context, found, tool_args)
                            if _blocked_verify:
                                return f"Denied: {_blocked_verify}"
                            _blocked_write = block_skipped_repair_write(state.context, found, tool_args)
                            if _blocked_write:
                                return f"Denied: {_blocked_write}"
                            result = await sys_tool_call(
                                tool, tool_args,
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
                            state.metadata["tool_calls"] = int(state.metadata.get("tool_calls", 0) or 0) + 1
                            return getattr(result, 'output', str(result)) if hasattr(result, 'output') else str(result)
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        # ---- File/Code syscall fallback ----
        file_result = await self._try_file_syscall(tool_name, tool_args, state)
        if file_result is not None:
            return str(file_result)
        return f"Tool not found: {tool_name}"
