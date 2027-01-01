"""ReAct step orchestration（从 _facade 迁出，Phase 2）。

职责：单步 reason→act→observe 编排、streak/drift、self-correct。
非目标：skill/tool dispatch 实现、acceptance/done_verify、routing emit、learning。
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any, Optional, Tuple

from core.harness.execution.tool_calling import parse_action_call
from core.harness.infrastructure.hooks import HookPhase
from core.harness.interfaces.loop import LoopState, LoopStateEnum
from core.harness.syscalls import sys_llm_generate


class ReActStepMixin:
    """ReActLoop 的 step / act / observe mixin。"""

    def _update_streak(self, action_result: Any) -> None:
        """Track consecutive 'not found' failures for stagnation detection."""
        self._not_found_streak = getattr(self, '_not_found_streak', 0)
        if action_result and "not found" in str(action_result).lower():
            self._not_found_streak += 1
        else:
            self._not_found_streak = 0

    def _detect_quality_drift(self, reasoning: str, state: LoopState) -> Tuple[bool, str]:
        if not isinstance(reasoning, str) or not reasoning.strip():
            return False, ""
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import DriftDetector
            snapshot = DriftDetector.capture_snapshot(reasoning, state.step_count)
            self._quality_history.append(snapshot)
            if len(self._quality_history) > DriftDetector.WINDOW_SIZE * 2:
                self._quality_history = self._quality_history[-DriftDetector.WINDOW_SIZE * 2:]
            return DriftDetector.check_drift(self._quality_history)
        except Exception:
            return False, ""

    async def _anti_divergence_action(self, reason: str, state: LoopState) -> str:
        prev = state.context.get("_drift_injection_count", 0)
        if prev >= 2:
            return "terminate"
        state.context["_drift_injection_count"] = prev + 1
        correction = f"SYSTEM REMINDER: quality decline detected ({reason}). Re-evaluate your approach."
        state.context.setdefault("messages", []).append({"role": "user", "content": correction})
        # Auto-record entropy for production readiness tracking
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import DriftDetector
            agent_id = state.context.get("_agent_id", "")
            DriftDetector.record_entropy(
                agent_id=str(agent_id),
                drift_type="quality_drift",
                severity="warning",
                description=reason,
            )
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        return "continue"

    async def step(self, state: LoopState) -> LoopState:
        """Execute single ReAct step: reason -> act -> observe.
        Args:
            state: state 参数。
        """
        state.step_count += 1

        # Feed WakeScheduler idle monitor (A1.4 — only on step 1, actual user msg)
        if state.step_count == 1:
            try:
                from core.harness.scheduler.wake_scheduler import get_wake_scheduler
                get_wake_scheduler().mark_interaction()
            except Exception:
                logging.getLogger(__name__).debug('step failed', exc_info=True)

        # Emit step_start + context_snapshot (first step only) for zero-black-box tree
        try:
            from core.services.execution_store import get_execution_store
            store = get_execution_store()
            agent_id = state.context.get("_agent_id") or "react"
            step_span_id = f"step:{agent_id}:{state.step_count}"
            state.context["_current_step_span_id"] = step_span_id
            _run_id = state.context.get("_run_id") or ""
            _parent = f"agent:{agent_id}:start"
            try:
                from core.harness.observation.run_graph import open_node as _rg_open
                if _run_id:
                    await _rg_open(
                        str(_run_id),
                        step_span_id,
                        kind="step",
                        name=f"step_{state.step_count}",
                        parent_id=_parent,
                        label=f"step_{state.step_count}",
                        role="container",
                        audit=True,
                    )
                else:
                    raise RuntimeError("no run_id")
            except Exception:
                await store.add_syscall_event({
                    "id": f"{_run_id or '?'}:step:{state.step_count}",
                    "span_id": step_span_id,
                    "parent_span_id": _parent,
                    "kind": "step", "name": f"step_{state.step_count}", "status": "running",
                    "run_id": _run_id,
                    "start_time": time.time(),
                    "step_number": state.step_count,
                })
            if state.step_count == 1:
                from core.harness.kernel.execution_context import get_active_workspace_context
                ws = get_active_workspace_context()
                await store.add_syscall_event({
                    "id": f"{state.context.get('_run_id','?')}:context",
                    "span_id": f"context:{agent_id}",
                    "parent_span_id": f"agent:{agent_id}:start",
                    "kind": "context", "name": "context_snapshot", "status": "ok",
                    "run_id": state.context.get("_run_id") or "",
                    "start_time": time.time(),
                    "args": {
                        "toolset": str(getattr(ws, 'toolset', '')) if ws else '',
                        "mcp_ids": getattr(ws, 'mcp_ids', None) if ws else None,
                        "max_steps": int(getattr(self._config, 'max_steps', 0) or 0),
                        "max_tokens": int(getattr(self._config, 'max_tokens', 0) or 0),
                    },
                })
            # Visible marker on EVERY step (not only step_1): about to enter
            # pre-LLM prep. run-91896f56fcd9 step_2 hung with zero children
            # because this marker was step_1-only → black-box / orphan blind.
            await store.add_syscall_event({
                "id": f"{state.context.get('_run_id','?')}:pre_llm_prep:{state.step_count}",
                "span_id": f"{state.context.get('_run_id','?')}:pre_llm_prep",
                "parent_span_id": step_span_id,
                "kind": "context",
                "name": "pre_llm_prep",
                "status": "running",
                "run_id": state.context.get("_run_id") or "",
                "start_time": time.time(),
                "args": {
                    "coding_policy_profile": str(
                        state.context.get("_coding_policy_profile") or ""
                    ),
                    "step_count": int(state.step_count or 0),
                },
            })
        except Exception as e:
            logging.warning(str(e), exc_info=True)

        state.history.append({
            "step": state.step_count,
            "node": self._current_node,
            "state": state.current.value
        })

        # Context Reflect: inject clean-boundary note after compaction refresh
        if state.metadata.pop("context_reflect", False):
            reflect_note = (
                "\n\n[SYSTEM NOTE: Context Reflect]\n"
                "Your context has just been refreshed via compaction. "
                "The conversation history above is a compressed summary of the prior session. "
                "Treat this as a clean mental state: rely on what is in the summary, "
                "not on memories of details that may no longer be present. "
                "Verify facts against the current state before acting on them. "
                "Do NOT skip validation steps just because the context is shorter now."
            )
            msgs = state.context.get("messages") or []
            if msgs and isinstance(msgs, list):
                msgs.append({"role": "user", "content": reflect_note})

        # Resume semantics: if kernel is resuming from a paused state, we may skip reasoning
        # and re-run the previous action after approval is granted.
        if state.metadata.pop("resume_skip_reason", False):
            reasoning = state.context.get("reasoning", "")
        else:
            bootstrap = self._maybe_bootstrap_skill_delivery_once(state)
            if bootstrap:
                state.current = LoopStateEnum.REASONING
                reasoning = bootstrap
                state.context["reasoning"] = reasoning
                self._remember_repair_candidates(state)
            else:
                await self._trigger_hook(HookPhase.PRE_REASONING, state.context)
                state.current = LoopStateEnum.REASONING
                reasoning = await self._reason(state)
                state.context["reasoning"] = reasoning
                self._remember_repair_candidates(state)
                try:
                    import asyncio as _aio_post_reason
                    await _aio_post_reason.wait_for(
                        self._trigger_hook(HookPhase.POST_REASONING, state.context),
                        timeout=3.0,
                    )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "POST_REASONING skipped", exc_info=True
                    )
                drift, reason = self._detect_quality_drift(reasoning, state)
                if drift:
                    state.context["_reasoning_drift"] = reason
                    action_result = await self._anti_divergence_action(reason, state)
                    if action_result == "terminate":
                        state.context["_stop_reason"] = reason
                        state.current = LoopStateEnum.ERROR
                        return state
        # Parse TODO_DONE markers from reasoning too (more "seamless")
        try:
            await self._apply_todo_done_markers(state, str(reasoning or ""), source="reasoning")
        except Exception as e:
            logging.warning(str(e), exc_info=True)

        # Support the "finish directly" semantics: when the model emits DONE/FINAL
        # with no action call, end directly (mock LLM / pure conversation).
        try:
            raw = str(reasoning or "")
            from core.harness.execution.completion_receipt import (
                is_terminal_done_marker,
                strip_terminal_done_marker,
            )
            # Same leading-marker rule as observe / compiled ReAct (not mid-string).
            if is_terminal_done_marker(raw):
                final_text = strip_terminal_done_marker(raw)
                _skill_body = self._skill_delivery_body(state)
                if (not final_text or len(final_text) < 40) and _skill_body:
                    final_text = _skill_body
                from core.harness.execution.execution_seal import seal_answer_with_receipts
                final_text, _seal = seal_answer_with_receipts(final_text, state.context)
                state.context["output"] = final_text
                try:
                    from core.services.execution_store import get_execution_store
                    store = get_execution_store()
                    await store.add_syscall_event({
                        "id": f"{state.context.get('_run_id','?')}:done:{state.step_count}",
                        "span_id": f"done:{state.context.get('_agent_id','react')}:{state.step_count}",
                        "parent_span_id": state.context.get("_current_step_span_id"),
                        "kind": "done", "name": "final_answer", "status": _seal,
                        "run_id": state.context.get("_run_id") or "",
                        "start_time": time.time(),
                        "result": {"answer": final_text[:50000], "source": "final_answer"},
                        "step_number": state.step_count,
                    })
                except Exception as e:
                    logging.warning(str(e), exc_info=True)
                # Optional: auto-complete current todo when finishing (best-effort)
                try:
                    if os.getenv("AIPLAT_RUN_STATE_AUTO_COMPLETE_ON_DONE", "true").lower() in ("1", "true", "yes", "y"):
                        rs = state.context.get("run_state")
                        if isinstance(rs, dict):
                            # Use current_todo_id injected in prompt, if present
                            cur_id = None
                            try:
                                todo = rs.get("todo") if isinstance(rs.get("todo"), list) else []
                                from ...restatement.run_state import pick_next_todo

                                top = pick_next_todo(todo) if isinstance(todo, list) else None
                                cur_id = str((top or {}).get("id") or "").strip() or None
                            except Exception:
                                cur_id = None
                            if cur_id:
                                from core.harness.restatement.run_state import set_todo_status
                                state.context["run_state"] = set_todo_status(rs, todo_id=cur_id, status="completed", source="auto_complete_on_done")
                                await self._persist_run_state(state, source="auto_complete_on_done", extra={"todo_id": cur_id})
                except Exception as e:
                    logging.warning(str(e), exc_info=True)
                _veto = self._acceptance_gate(state)
                if _veto:
                    self._apply_acceptance_veto(state, _veto)
                    return state
                # Deterministic evaluation gate: run workbench threshold check before
                # allowing the agent to declare completion (Agent runtime deterministic constraint — layer 2)
                _eval_veto = self._deterministic_eval(state)
                if _eval_veto:
                    self._apply_acceptance_veto(state, _eval_veto)
                    return state
                await self._eager_finalize_agent_row(
                    state, output_text=str(final_text), source="reason_final_answer"
                )
                await self._close_leftover_running_syscalls(
                    state,
                    status="ok" if _seal == "ok" else "failed",
                    error="" if _seal == "ok" else f"completion_{_seal}",
                )
                return self._commit_react_finish(state)
        except Exception as e:
            logging.warning(str(e), exc_info=True)

        # LLM timeout/error text must NOT become auto_done (run-80d7a: llm_timeout →
        # "Model error: …" treated as plain answer → auto_done + stuck running).
        _rs_fail = str(reasoning or "").strip()
        _llm_failed = bool(state.context.pop("_llm_call_failed", None))
        _looks_model_err = (
            _rs_fail.lower().startswith("model error:")
            or "llm_timeout" in _rs_fail.lower()
            or "timed out" in _rs_fail.lower()
            or "timeout" in _rs_fail.lower() and "model error" in _rs_fail.lower()
        )
        if _llm_failed or _looks_model_err:
            note = (
                "[LLM ERROR] Generation failed "
                f"({_rs_fail[:400] or 'unknown'}). Do not DONE yet — "
                "retry `code_generation` with a shorter request, or wait for the model."
            )
            state.context.setdefault("messages", []).append({"role": "user", "content": note})
            state.context["observation"] = note
            if str(state.context.get("_stop_reason") or "") == "llm_failure_exhausted":
                state.context["output"] = _rs_fail or note
                # Flag before finalize so Agent row is not sealed as completed.
                state.context["_force_failed_status"] = "timeout"
                if not state.context.get("error"):
                    state.context["error"] = _rs_fail or "llm_failure_exhausted"
                await self._eager_finalize_agent_row(
                    state,
                    output_text=str(state.context.get("output") or note),
                    source="reason_llm_failure_exhausted",
                )
                return self._commit_react_finish(state)
            state.current = LoopStateEnum.REASONING
            return state
        # Auto-detect final output / stagnation
        parsed = parse_action_call(reasoning) if reasoning else None
        # Extract text from JSON envelopes (chitchat / done).
        # Used by Qwen-family models. Handles both raw JSON and fenced code blocks.
        # Do NOT unwrap skill_call/tool_call — those must stay as actions.
        if not parsed and reasoning:
            try:
                _raw = str(reasoning).strip()
                # Strip markdown code fences (```json ... ``` or ``` ... ```)
                _fenced = re.sub(r'^```(?:json\s*)?\n?', '', _raw)
                _fenced = re.sub(r'\n?```\s*$', '', _fenced)
                _t = json.loads(_fenced) if _fenced != _raw else json.loads(_raw)
                if isinstance(_t, dict):
                    _typ = str(_t.get("type") or "").strip().lower()
                    if _typ in ("skill_call", "tool_call", "action_call", "function_call"):
                        # Re-parse after fence strip so act path can run the skill
                        parsed = parse_action_call(_fenced if _fenced != _raw else _raw)
                    elif _typ == "chitchat":
                        reasoning = str(_t.get("input") or _t.get("text") or reasoning)
                    elif _typ == "done" or (_t.get("answer") and _typ in ("", "done", "final", "response")):
                        # ReAct prompt asks for {"type":"done","answer":"..."}; never surface raw envelope
                        reasoning = str(_t.get("answer") or _t.get("text") or _t.get("response") or reasoning)
                    elif _t.get("answer") and len(_t) <= 4:
                        reasoning = str(_t.get("answer"))
            except Exception:
                try:
                    _t = json.loads(reasoning)
                    if isinstance(_t, dict):
                        _typ = str(_t.get("type") or "").strip().lower()
                        if _typ in ("skill_call", "tool_call", "action_call", "function_call"):
                            parsed = parse_action_call(reasoning)
                        elif _typ == "chitchat":
                            reasoning = str(_t.get("input") or _t.get("text") or reasoning)
                        elif _typ == "done" or _t.get("answer"):
                            reasoning = str(_t.get("answer") or _t.get("text") or _t.get("response") or reasoning)
                except Exception:
                    logging.getLogger(__name__).debug('code failed', exc_info=True)
        # If LLM returns text answer (no tool/skill call) → treat as final output
        if not parsed and len(str(reasoning or "").strip()) > 0:
            _out = str(reasoning or "").strip()
            # Pending skill_call JSON must never become auto_done / eager finalize
            try:
                from core.harness.utils.execute_session import looks_like_pending_action_envelope
                if looks_like_pending_action_envelope(_out):
                    state.context["_pseudo_tool"] = True
                    note = (
                        "[ACCEPTANCE GATE] Output looks like a skill_call/tool_call envelope — "
                        "emit a structured skill/tool action (not DONE with the call JSON)."
                    )
                    state.context.setdefault("messages", []).append(
                        {"role": "user", "content": note}
                    )
                    state.context["observation"] = note
                    state.current = LoopStateEnum.REASONING
                    return state
            except Exception:
                logging.getLogger(__name__).debug(
                    "pending action envelope guard skipped", exc_info=True
                )
            _skill_body = self._skill_delivery_body(state)
            # Empty/short DONE answer must not wipe a delivered skill artifact
            if (not _out or len(_out) < 40 or _out in ("{}", "null", "None")) and _skill_body:
                _out = _skill_body
            elif _skill_body and len(_skill_body) > len(_out) * 2 and str(state.context.get("_skill_delivery") or "").lower() == "once":
                # Prefer substantial skill body over a brief DONE summary
                _out = _skill_body
            try:
                from core.harness.utils.answer_extractor import choose_loop_final_output
                _out = choose_loop_final_output(_out, self._primary_skill_text(state) or _skill_body)
            except Exception:
                logging.getLogger(__name__).debug(
                    "choose_loop_final_output skipped", exc_info=True
                )
            from core.harness.execution.execution_seal import seal_answer_with_receipts
            _out, _seal = seal_answer_with_receipts(_out, state.context)
            state.context["output"] = _out
            _veto = self._acceptance_gate(state)
            if _veto:
                self._apply_acceptance_veto(state, _veto)
                return state
            try:
                from core.services.execution_store import get_execution_store
                store = get_execution_store()
                _done_t = time.time()
                await store.add_syscall_event({
                    "id": f"{state.context.get('_run_id','?')}:done:{state.step_count}",
                    "span_id": f"done:{state.context.get('_agent_id','react')}:{state.step_count}",
                    "parent_span_id": state.context.get("_current_step_span_id"),
                    "kind": "done", "name": "auto_done", "status": _seal,
                    "run_id": state.context.get("_run_id") or "",
                    "start_time": _done_t,
                    "end_time": _done_t,
                    "duration_ms": 0,
                    # Keep enough text for orphan-watch recovery (was [:500] → finalize failed).
                    "result": {"answer": str(_out)[:50000], "source": "auto_done"},
                    "step_number": state.step_count,
                })
            except Exception as e:
                logging.warning(str(e), exc_info=True)
            # Eager-finalize Agent row + RunGraph BEFORE POST_LOOP teardown.
            # Same hang class as skill_delivery_once: FINISHED + auto_done on canvas
            # while Agent status stays 「执行中」until background upsert (or forever).
            await self._eager_finalize_agent_row(
                state, output_text=str(_out), source="reason_auto_done"
            )
            await self._close_leftover_running_syscalls(
                state,
                status="ok" if _seal == "ok" else "failed",
                error="" if _seal == "ok" else f"completion_{_seal}",
            )
            return self._commit_react_finish(state)
        if parsed and parsed.kind == "none" and len(str(reasoning or "").strip()) > 200:
            from core.harness.execution.execution_seal import seal_answer_with_receipts
            _none_out, _none_seal = seal_answer_with_receipts(str(reasoning), state.context)
            state.context["output"] = _none_out
            _none_veto = self._acceptance_gate(state)
            if _none_veto:
                self._apply_acceptance_veto(state, _none_veto)
                return state
            await self._eager_finalize_agent_row(
                state, output_text=str(_none_out), source="reason_parsed_none"
            )
            await self._close_leftover_running_syscalls(
                state,
                status="ok" if _none_seal == "ok" else "failed",
                error="" if _none_seal == "ok" else f"completion_{_none_seal}",
            )
            return self._commit_react_finish(state)
        if getattr(self, '_not_found_streak', 0) >= 3 and len(str(reasoning or "").strip()) > 20:
            from core.harness.execution.execution_seal import seal_answer_with_receipts
            _nf_out, _nf_seal = seal_answer_with_receipts(str(reasoning), state.context)
            state.context["output"] = _nf_out
            _nf_veto = self._acceptance_gate(state)
            if _nf_veto:
                self._apply_acceptance_veto(state, _nf_veto)
                return state
            await self._eager_finalize_agent_row(
                state, output_text=str(_nf_out), source="reason_not_found_streak"
            )
            await self._close_leftover_running_syscalls(
                state,
                status="ok" if _nf_seal == "ok" else "failed",
                error="" if _nf_seal == "ok" else f"completion_{_nf_seal}",
            )
            return self._commit_react_finish(state)

        state.current = LoopStateEnum.ACTING
        await self._trigger_hook(HookPhase.PRE_ACT, state.context)
        action_result = await self._act(state)
        state.context["action_result"] = action_result
        self._update_streak(action_result)

        # Track for Howl stall detection
        if not hasattr(self, '_recent_actions'):
            self._recent_actions = []
        if not hasattr(self, '_recent_errors'):
            self._recent_errors = []
        if not hasattr(self, '_last_output_time'):
            self._last_output_time = 0.0
        tool_name = getattr(parsed, 'tool_name', '') or getattr(parsed, 'fn', '') or str(parsed)[:40] if parsed else ''
        try:
            from core.harness.execution.completion_receipt import (
                infer_receipt_status,
                record_tool_receipt,
            )
            _seal = infer_receipt_status(action_result)
            record_tool_receipt(
                state.context,
                tool=str(tool_name or ""),
                status=_seal,
                detail=str(action_result or "")[:500],
            )
            act_status = "completed" if _seal == "ok" else "failed"
        except Exception:
            logging.getLogger(__name__).debug("tool receipt skipped", exc_info=True)
            act_status = (
                "completed"
                if action_result and "error" not in str(action_result).lower()
                else "failed"
            )
        self._recent_actions.append({"tool": tool_name, "status": act_status, "step": state.step_count})
        if act_status == "failed":
            self._recent_errors.append({"tool": tool_name, "error": str(action_result)[:100], "step": state.step_count})
        if action_result and len(str(action_result)) > 20:
            import time as _time
            self._last_output_time = _time.time()
        # Keep last 10 entries
        if len(self._recent_actions) > 10:
            self._recent_actions = self._recent_actions[-10:]
        if len(self._recent_errors) > 5:
            self._recent_errors = self._recent_errors[-5:]

        await self._trigger_hook(HookPhase.POST_ACT, state.context)

        # Schema retry — if action failed due to schema validation, inject hint and retry
        action_error = str(getattr(action_result, "error", "")) if action_result else ""
        if "schema_validation_failed" in action_error:
            if not hasattr(self, '_schema_retry_count'):
                self._schema_retry_count = 0
            if self._schema_retry_count < 3:
                self._schema_retry_count += 1
                hint = action_error.split("schema_validation_failed: ", 1)[-1] if ": " in action_error else action_error
                state.context.setdefault("messages", []).append({"role": "user", "content": hint})
                state.context["_schema_retry"] = self._schema_retry_count
                state.current = LoopStateEnum.REASONING
                return state
            else:
                state.context["_schema_retry_exhausted"] = True

        # If a syscall requested pause (approval_required / policy_denied), stop here.
        if state.metadata.get("pause_requested"):
            state.current = LoopStateEnum.PAUSED
            return state

        state.current = LoopStateEnum.OBSERVING
        await self._trigger_hook(HookPhase.PRE_OBSERVE, state.context)
        observation = await self._observe(state)
        # Clean internal markers + raw JSON from observation before it reaches the UI
        import re as _re_clean, json as _json_clean
        observation = _re_clean.sub(r'TODO_DONE:\d+\s*', '', str(observation or ''))
        # Strip skill_call/tool_call JSON blocks (handles nested braces via JSONDecoder)
        text = observation
        result_parts = []
        idx = 0
        while idx < len(text):
            brace = text.find('{', idx)
            if brace < 0:
                result_parts.append(text[idx:])
                break
            result_parts.append(text[idx:brace])
            try:
                obj, end = _json_clean.JSONDecoder().raw_decode(text, brace)
                if isinstance(obj, dict) and obj.get("type") in ("skill_call", "tool_call"):
                    skill_name = obj.get("skill", obj.get("tool", ""))
                    tag = f'[🔧 {skill_name}]' if skill_name else '[🔧 skill call]'
                    result_parts.append(tag)
                else:
                    result_parts.append(text[brace:brace + end - brace])
                idx = brace + end
            except (_json_clean.JSONDecodeError, ValueError):
                result_parts.append(text[brace])
                idx = brace + 1
        observation = ''.join(result_parts)
        try:
            from core.harness.execution.context_offload import maybe_offload_text
            observation, _off_path = maybe_offload_text(
                state.context,
                label="observation",
                text=observation,
            )
        except Exception:
            logging.getLogger(__name__).debug("observation offload skipped", exc_info=True)
        state.context["observation"] = observation
        state.context.setdefault("_observations", []).append(observation)
        await self._trigger_hook(HookPhase.POST_OBSERVE, state.context)
        # skill_delivery=once + primary coding skill timed out → seal failed now.
        # Continuing to REASONING nests more LLM calls on a saturated local model
        # (run-e1bd45c04b80: code_generation failed/timeout then generate left running).
        if (
            str(state.context.get("_skill_delivery") or "").lower() == "once"
            and not state.context.get("_primary_skill_delivered")
            and not state.context.get("_skill_delivery_finalized")
            and not state.context.get("_agent_row_finalized")
        ):
            _obs_l = str(observation or "").lower()
            if _obs_l.startswith("skill error:") and (
                "timed out" in _obs_l
                or "llm_timeout" in _obs_l
                or "timeout after" in _obs_l
                or "skill execution timed out" in _obs_l
            ):
                body_err = str(observation or "")[:20000]
                state.context["output"] = body_err
                state.context["_skill_delivery_finalized"] = True
                state.context["_force_failed_status"] = "timeout"
                await self._eager_finalize_agent_row(
                    state,
                    output_text=body_err,
                    source="observe_primary_skill_timeout",
                )
                try:
                    from core.services.execution_store import get_execution_store
                    _rid = str(state.context.get("_run_id") or "")
                    _st = get_execution_store()
                    if _rid and hasattr(_st, "close_running_syscall_events"):
                        await _st.close_running_syscall_events(
                            _rid,
                            status="timeout",
                            error="primary_skill_timeout_seal",
                        )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "close syscalls after primary skill timeout skipped",
                        exc_info=True,
                    )
                return self._commit_react_finish(state)
        # skill_delivery=once: skill body is the deliverable — do not rely on a second
        # LLM "DONE" round (often emits empty answer → quality empty_output).
        if (
            str(state.context.get("_skill_delivery") or "").lower() == "once"
            and state.context.get("_primary_skill_delivered")
            and not state.context.get("_skill_delivery_finalized")
        ):
            body = self._skill_delivery_body(state)
            if body:
                try:
                    from core.management.execution_quality_review import (
                        is_non_deliverable_coding_output,
                    )
                    _in = str(state.context.get("_user_task") or "").strip()
                    if is_non_deliverable_coding_output(
                        input_text=_in,
                        output_text=body,
                        raw_out={"text": body},
                        hints=" ".join(self._resolved_bound_skill_ids(state)),
                        scope="skill",
                    ):
                        # Drop false delivery mark; keep looping for a real skill body
                        state.context.pop("_primary_skill_delivered", None)
                        state.context.pop("_primary_skill_output", None)
                        retries = int(state.context.get("_thin_delivery_retries") or 0) + 1
                        state.context["_thin_delivery_retries"] = retries
                        follow = self._pending_coding_followup(state)
                        follow_bit = (
                            f" After a substantial body, call `{follow}`, then DONE."
                            if follow
                            else " Then DONE."
                        )
                        note = (
                            "[ACCEPTANCE GATE] Primary skill output is clarify-only or a thin "
                            "DONE/## FILE stub — retry `code_generation` with full runnable "
                            f"function/class/component bodies (not empty ## FILE headers)."
                            f"{follow_bit} (thin-retry {retries})"
                        )
                        state.context.setdefault("messages", []).append(
                            {"role": "user", "content": note}
                        )
                        state.current = LoopStateEnum.REASONING
                        return state
                except Exception:
                    logging.getLogger(__name__).debug(
                        "skill_delivery_once substance check skipped", exc_info=True
                    )
                follow = self._pending_coding_followup(state)
                if follow:
                    # Deterministic follow-up: call autoreview/etc. once without another
                    # LLM round. Nudge→reason was sealing incomplete (run-34307006ab2a)
                    # or nesting LLM hangs (run-1d72db0b704b).
                    if not state.context.get("_auto_followup_dispatched"):
                        state.context["_auto_followup_dispatched"] = True
                        # Close stale pre_llm_prep so orphan_watchdog does not treat the
                        # whole run as prep-stalled while follow-up LLM runs
                        # (run-2ff29a641bf5).
                        try:
                            _rid_prep = str(state.context.get("_run_id") or "")
                            if _rid_prep:
                                from core.harness.utils.execute_session import (
                                    emit_pre_llm_prep_close,
                                )
                                from core.services.execution_store import (
                                    get_execution_store as _ges_fu,
                                )
                                await emit_pre_llm_prep_close(
                                    _ges_fu(),
                                    _rid_prep,
                                    status="ok",
                                    step_count=state.step_count,
                                    parent_span_id=str(
                                        state.context.get("_current_step_span_id") or ""
                                    ),
                                    reason="before_auto_followup",
                                )
                        except Exception:
                            logging.getLogger(__name__).debug(
                                "pre_llm_prep close before auto followup skipped",
                                exc_info=True,
                            )
                        try:
                            from core.harness.execution.tool_calling import ParsedActionCall
                            import asyncio as _aio_fu
                            # Body is already in state (_primary_skill_output);
                            # _dispatch_skill_call stages it into GIT_* for stock autoreview.
                            parsed_fu = ParsedActionCall(
                                kind="skill",
                                name=str(follow),
                                args={
                                    "target": "diff",
                                    "focus": "comprehensive",
                                    "panel": "auto",
                                },
                                raw=f'{{"type":"skill_call","skill":"{follow}"}}',
                                format="json",
                            )
                            rid_fu = self._init_routing_id(state)
                            try:
                                _fu_budget = float(
                                    os.getenv("AIPLAT_AUTO_FOLLOWUP_TIMEOUT", "180") or "180"
                                )
                            except Exception:
                                _fu_budget = 180.0
                            try:
                                fu_out = await _aio_fu.wait_for(
                                    self._dispatch_skill_call(state, parsed_fu, rid_fu),
                                    timeout=max(30.0, _fu_budget),
                                )
                            except _aio_fu.TimeoutError:
                                logging.getLogger(__name__).warning(
                                    "auto follow-up skill `%s` timed out — sealing primary body",
                                    follow,
                                )
                                state.context["_coding_veto_last_reason"] = (
                                    f"follow-up skill `{follow}` timed out on auto-dispatch"
                                )
                                fu_out = None
                            if fu_out is not None:
                                state.context["action_result"] = fu_out
                                state.context["observation"] = str(fu_out or "")[:20000]
                                # Keep prior observation list coherent for UI
                                state.context.setdefault("_observations", []).append(
                                    str(fu_out or "")[:4000]
                                )
                        except Exception:
                            logging.getLogger(__name__).warning(
                                "auto follow-up skill `%s` failed; sealing primary body",
                                follow,
                                exc_info=True,
                            )
                    follow_left = self._pending_coding_followup(state)
                    _dv_fu = (
                        state.context.get("_done_verify")
                        if isinstance(state.context, dict)
                        else {}
                    )
                    _hard_review = isinstance(_dv_fu, dict) and bool(
                        _dv_fu.get("require_review")
                    )
                    if follow_left and _hard_review:
                        # SOP Step 5: never soft-seal success without autoreview
                        # receipt (skill_delivery=once used to bypass DONE verify).
                        _obs = str(
                            state.context.get("observation")
                            or state.context.get("action_result")
                            or ""
                        )
                        if "Skill not found:" in _obs:
                            _rr_reason = (
                                f"done_verify: require_review — follow-up skill "
                                f"`{follow_left}` not found in registry"
                            )
                        else:
                            _rr_reason = (
                                f"done_verify: require_review — follow-up skill "
                                f"`{follow_left}` not completed after auto-dispatch"
                            )
                        state.context["_require_review_incomplete"] = True
                        state.context["_done_verify_last_reason"] = _rr_reason
                        state.context["_coding_veto_last_reason"] = _rr_reason
                        state.context["error"] = _rr_reason
                        state.context["output"] = body
                        state.context["_skill_delivery_finalized"] = True
                        await self._eager_finalize_agent_row(
                            state,
                            output_text=body,
                            source="observe_auto_followup_review_incomplete",
                        )
                        try:
                            from core.services.execution_store import get_execution_store
                            _rid = str(state.context.get("_run_id") or "")
                            _st = get_execution_store()
                            if _rid and hasattr(_st, "close_running_syscall_events"):
                                await _st.close_running_syscall_events(
                                    _rid,
                                    status="error",
                                    error="require_review_incomplete",
                                )
                        except Exception:
                            logging.getLogger(__name__).debug(
                                "close syscalls after require_review incomplete skipped",
                                exc_info=True,
                            )
                        state.current = LoopStateEnum.ERROR
                        return state
                    if follow_left:
                        state.context["_coding_veto_exhausted"] = True
                        state.context["_coding_veto_last_reason"] = (
                            f"follow-up skill `{follow_left}` not completed after auto-dispatch"
                        )
                    state.context["output"] = body
                    body = self._stamp_output_receipts(state)
                    _seal_veto = self._done_verify_seal_reason(state)
                    if _seal_veto:
                        return await self._abort_observe_seal(state, body, _seal_veto)
                    state.context["_skill_delivery_finalized"] = True
                    await self._eager_finalize_agent_row(
                        state,
                        output_text=body,
                        source="observe_auto_followup_seal",
                    )
                    # Close leftover skill/LLM rows so orphan_watchdog does not see
                    # nested "started" spans after FINISHED (run-054f7ace3a17).
                    try:
                        from core.services.execution_store import get_execution_store
                        _rid = str(state.context.get("_run_id") or "")
                        _st = get_execution_store()
                        if _rid and hasattr(_st, "close_running_syscall_events"):
                            await _st.close_running_syscall_events(
                                _rid,
                                status="ok",
                                error="auto_followup_seal_close",
                            )
                    except Exception:
                        logging.getLogger(__name__).debug(
                            "close syscalls after auto followup seal skipped",
                            exc_info=True,
                        )
                    return self._commit_react_finish(state)
                state.context["output"] = body
                _seal_veto = self._done_verify_seal_reason(state)
                if _seal_veto:
                    return await self._abort_observe_seal(state, body, _seal_veto)
                state.context["_skill_delivery_finalized"] = True
                try:
                    from core.services.execution_store import get_execution_store
                    store = get_execution_store()
                    _once_t = time.time()
                    await store.add_syscall_event({
                        "id": f"{state.context.get('_run_id','?')}:done:{state.step_count}",
                        "span_id": f"done:{state.context.get('_agent_id','react')}:{state.step_count}",
                        "parent_span_id": state.context.get("_current_step_span_id"),
                        "kind": "done",
                        "name": "skill_delivery_once",
                        "status": "ok",
                        "run_id": state.context.get("_run_id") or "",
                        "start_time": _once_t,
                        "end_time": _once_t,
                        "duration_ms": 0,
                        "result": {"answer": body[:50000], "source": "primary_skill"},
                        "step_number": state.step_count,
                    })
                except Exception as e:
                    logging.warning(str(e), exc_info=True)
                # Eager-finalize Agent row + RunGraph BEFORE POST_LOOP teardown.
                # Otherwise SECI/hooks can hang and UI stays 「执行中」forever.
                await self._eager_finalize_agent_row(
                    state, output_text=body, source="observe_skill_delivery_once"
                )
                return self._commit_react_finish(state)
        # Bound handler skill already produced the artifact (test_executor report).
        # Do not wait for a second DONE LLM (run-74a19d55326c: skill 205ms then
        # step_1 hung 419s with observation already green).
        if (
            state.context.get("_primary_skill_delivered")
            and not state.context.get("_skill_delivery_finalized")
            and not state.context.get("_agent_row_finalized")
            and not self._pending_coding_followup(state)
        ):
            body = self._skill_delivery_body(state)
            if len(body) >= 40:
                state.context["output"] = body
                _seal_veto = self._done_verify_seal_reason(state)
                if _seal_veto:
                    return await self._abort_observe_seal(state, body, _seal_veto)
                state.context["_skill_delivery_finalized"] = True
                await self._eager_finalize_agent_row(
                    state, output_text=body, source="observe_bound_skill_delivery"
                )
                await self._close_leftover_running_syscalls(
                    state, status="ok", error="observe_bound_skill_seal"
                )
                return self._commit_react_finish(state)

        # Optional: auto-complete todo items from explicit markers in logs/results.
        # Format: "TODO_DONE:<todo_id>" (can appear multiple times)
        try:
            await self._apply_todo_done_markers(state, f"{state.context.get('action_result','')}\n{observation}", source="observation")
        except Exception as e:
            logging.warning(str(e), exc_info=True)

        # Howl — runtime stall detection & intervention
        try:
            from core.harness.intervention.howl import Howl
            if not hasattr(self, '_howl'):
                self._howl = Howl()
            intervention = self._howl.check(
                last_actions=getattr(self, '_recent_actions', [])[-5:],
                tool_errors=getattr(self, '_recent_errors', [])[-3:],
                last_output_time=getattr(self, '_last_output_time', 0.0),
            )
            if intervention.triggered:
                state.context.setdefault("messages", []).append({"role": "user", "content": intervention.hint_message})
                state.context["_howl_stall"] = intervention.details
        except Exception as e:
            logging.warning(str(e), exc_info=True)

        from core.harness.execution.completion_receipt import is_terminal_done_marker
        if is_terminal_done_marker(observation):
            _obs_out = str(
                state.context.get("output")
                or state.context.get("action_result")
                or observation
                or ""
            ).strip()
            state.context["output"] = _obs_out
            _obs_out = self._stamp_output_receipts(state)
            # Marker text alone must not skip done_verify / require_review.
            _obs_veto = self._acceptance_gate(state)
            if _obs_veto:
                self._apply_acceptance_veto(state, _obs_veto)
                return state
            await self._eager_finalize_agent_row(
                state, output_text=_obs_out, source="observe_done_marker"
            )
            self._commit_react_finish(state)

        return state

    # skill/tool dispatch → ReActDispatchMixin (Phase 2)
    def _remember_repair_candidates(self, state: LoopState) -> None:
        try:
            from core.harness.execution.completion_receipt import remember_repair_candidates
            remember_repair_candidates(state.context)
        except Exception:
            logging.getLogger(__name__).debug("remember_repair_candidates skipped", exc_info=True)
    async def _act(self, state: LoopState) -> str:
        """Acting phase — execute tool or skill (thin orchestrator, P1-6)."""
        reasoning = state.context.get("reasoning", "")
        parsed = parse_action_call(reasoning)
        routing_decision_id = self._init_routing_id(state)
        if not parsed:
            await self._emit_no_action(state, routing_decision_id)
            return "No action to execute"
        self._iters_since_skill += 1
        self._iters_since_memory += 1
        state.context["_capability_attempted"] = True
        if parsed.kind == "skill":
            # skill_delivery=once: do not re-invoke the same primary skill after success
            delivered = str(state.context.get("_primary_skill_delivered") or "").strip().lower()
            want = str(getattr(parsed, "name", "") or "").strip().lower()
            mode = str(state.context.get("_skill_delivery") or "").strip().lower()
            if mode == "once" and delivered and want and delivered == want:
                prev = state.context.get("_primary_skill_output")
                nxt = self._pending_coding_followup(state)
                if nxt:
                    steer = (
                        f"Do NOT call it again. Next call skill `{nxt}` "
                        f"(type=skill_call), then DONE."
                    )
                else:
                    steer = (
                        "Do NOT call it again. Output DONE / {\"type\":\"done\"} "
                        "with the prior result."
                    )
                return (
                    f"[skill_delivery=once] Skill `{parsed.name}` already delivered. "
                    f"{steer}\n\n"
                    f"""{str(prev or '')[:8000]}"""
                )
            return await self._dispatch_skill_call(state, parsed, routing_decision_id)
        return await self._dispatch_tool_call(state, parsed, routing_decision_id)
    async def _observe(self, state: LoopState) -> str:
        """Observing phase"""
        result = state.context.get("action_result", "")
        try:
            from core.services.execution_store import get_execution_store
            store = get_execution_store()
            await store.add_syscall_event({
                "id": f"{state.context.get('_run_id','?')}:observe:{state.step_count}",
                "span_id": f"observe:{state.context.get('_agent_id','react')}:{state.step_count}",
                "parent_span_id": state.context.get("_current_step_span_id"),
                "kind": "observe", "name": "observation",
                "status": (
                    "failed"
                    if state.context.get("_last_tool_receipt_status") == "failed"
                    else ("ok" if result else "empty")
                ),
                "run_id": state.context.get("_run_id") or "",
                "start_time": time.time(),
                "result": {"summary": str(result)[:500]},
                "step_number": state.step_count,
            })
        except Exception as e:
            logging.warning(str(e), exc_info=True)

        # §Skill 4: Inline self-correction — let Agent critique its own output
        corrected = await self._try_self_correct(result, state)
        if corrected:
            state.context["action_result"] = corrected
            result = corrected

        return result

    async def _try_self_correct(self, result: str, state: LoopState) -> str:
        """PostObserve: Agent self-critique → auto-fix if issues found.

        Uses prompt_loader templates reflection-critic + reflection-improve.
        Controlled by AIPLAT_SELF_CORRECT_ENABLED (default: true).
        Max 1 correction attempt per step to prevent infinite loops.
        Never run on Skill/tool failures — a second LLM here wedges the loop
        after architecture_lone_api rejects (run-467095c8289b: observe ok,
        then hung in self-correct with no step_2).
        Also skip after a successful skill_call: the skill body is the product
        (test_executor run-74a19d55326c: observation 7ms then step_1 stuck 419s
        in nested critic with no step_2 / no auto_done).
        """
        import asyncio as _aio_sc
        import os as _os
        enabled = _os.getenv("AIPLAT_SELF_CORRECT_ENABLED", "true")
        if enabled in ("0", "false", "no") or not result:
            return ""
        if state.context.get("skill_call") or state.context.get("_primary_skill_delivered"):
            return ""
        if state.context.get("_last_tool_receipt_status") == "failed":
            return ""
        text = str(result)
        head = text.lstrip()[:240].lower()
        # Failed skill/tool observations must go back to ReAct reason, not a
        # nested critic LLM that can starve local_llm_inflight / status API.
        if (
            head.startswith("skill error:")
            or head.startswith("denied:")
            or head.startswith("policy_denied")
            or "architecture_lone_api" in head
            or "lone_api_rejected" in head
            or "rejected output (do not treat as final answer)" in head
        ):
            return ""
        correction_count = state.context.get("_correction_count", 0)
        if correction_count >= 1:
            return ""
        # Hard cap so a wedged critic cannot leave the agent row running forever.
        try:
            sc_timeout = float(_os.getenv("AIPLAT_SELF_CORRECT_TIMEOUT_SECONDS", "45") or "45")
        except ValueError:
            sc_timeout = 45.0
        async def _critique_and_improve() -> str:
            from core.harness.utils.prompt_loader import _sync_resolve
            critique_prompt = _sync_resolve(
                "reflection-critic",
                output=text[:2000],
                dimensions="correctness, completeness, logical consistency, format compliance",
            )
            _sc_model = str(
                state.context.get("model")
                or getattr(getattr(loop, "_config", None), "model_name", "")
                or ""
            ).strip()
            if not _sc_model:
                try:
                    from core.harness.utils.model_injection import best_model_for_purpose

                    _sc_model = best_model_for_purpose("reasoning")
                except Exception:
                    _sc_model = ""
            critique = await sys_llm_generate(
                None,
                [{"role": "user", "content": critique_prompt}],
                model_name=_sc_model,
                max_tokens=4000,
                purpose="reasoning",
            )
            critique_text = critique.content if hasattr(critique, "content") else str(critique)
            if not critique_text or len(critique_text) < 20:
                return ""
            import json as _json
            verdict = "PASS"
            try:
                parsed = _json.loads(critique_text) if critique_text.strip().startswith("{") else {}
                verdict = parsed.get("verdict", "PASS")
            except Exception:
                verdict = "PASS"  # Non-JSON response → don't correct
            if verdict == "PASS":
                return ""
            improve_prompt = _sync_resolve(
                "reflection-improve",
                previous_output=text[:1500],
                feedback=critique_text[:1000],
            )
            improved = await sys_llm_generate(
                None,
                [{"role": "user", "content": improve_prompt}],
                model_name=_sc_model,
                max_tokens=4000,
                purpose="reasoning",
            )
            improved_text = improved.content if hasattr(improved, "content") else str(improved)
            if improved_text and len(improved_text) > 20:
                state.context["_correction_count"] = correction_count + 1
                state.context["_was_corrected"] = True
                logging.getLogger("loop.correct").info(
                    "Self-correction applied at step %d via reflection templates",
                    state.step_count,
                )
                return improved_text
            return ""
        try:
            return await _aio_sc.wait_for(_critique_and_improve(), timeout=sc_timeout)
        except _aio_sc.TimeoutError:
            logging.getLogger("loop.correct").warning(
                "Self-correction timed out after %.0fs — skipping (run_id=%s)",
                sc_timeout,
                state.context.get("_run_id"),
            )
        except Exception:
            logging.getLogger("loop.correct").debug("Self-correction skipped", exc_info=True)
        return ""
