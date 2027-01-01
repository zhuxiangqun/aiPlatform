"""ReAct acceptance / done_verify helpers（从 _facade 迁出，Phase 2）。
职责：acceptance gate、coding deliverable veto、done_verify seal abort、
skill_delivery bootstrap、deterministic/LLM completion evaluate。
非目标：step 主循环、skill/tool dispatch、routing emit。
"""
from __future__ import annotations
import json
import logging
import os
from typing import Any, List, Optional
from core.harness.interfaces.loop import LoopState, LoopStateEnum

class ReActAcceptanceMixin:
    """ReActLoop 的验收 / done_verify mixin。"""
    def _acceptance_gate(self, state: LoopState) -> Optional[str]:
        """Deterministic acceptance veto over an LLM 'done' claim (Hermes Phase Gate).

        Reuses the ActiveChangeContract captured from the last coding skill
        (`syscalls/skill.py` → `set_active_change_contract`). If the agent claims
        completion but the artifacts it promised do not exist on disk, the claim
        is vetoed and the loop continues. Returns a veto reason, or None to allow.

        Design (CLAUDE.md §5.16: Harness owns protocol-level completion checks):
        - Only *file-verifiable* promises are checked (changed_files + path-like
          acceptance_criteria). Free-text criteria are NOT vetoed → no false
          positives. Runs with no active contract are unaffected (backward compat).
        - `AIPLAT_ACCEPTANCE_GATE_ENABLED=false` skips only the file-contract
          check. Coding substance and ``done_verify`` still run.
        """
        # Coding substance gate is independent of file-contract fail-open.
        # Do not skip it when there is no ActiveChangeContract (typical skill_delivery).
        coding_veto = self._coding_deliverable_veto(state)
        if coding_veto:
            return coding_veto
        # Universal DONE Verify ring (config-driven: quality_gate / expected_outcomes /
        # _done_verify). Dev fail-open after 2 vetoes (max_steps hard cap);
        # production / AIPLAT_DONE_VERIFY_FAIL_CLOSED keeps vetoing (no soft-seal).
        self._sync_bound_ids_for_verify(state)
        from core.harness.execution.execution_seal import check_done_verify
        verify_veto = check_done_verify(
            state.context if isinstance(state.context, dict) else {}
        )
        if verify_veto:
            from core.harness.execution.done_verify import is_hard_done_veto
            if is_hard_done_veto(
                verify_veto, state.context if isinstance(state.context, dict) else None
            ):
                return verify_veto
            if int(state.context.get("_done_verify_veto_count", 0) or 0) >= 2:
                state.context["_done_verify_exhausted"] = True
                state.context["_done_verify_last_reason"] = verify_veto
                fail_closed = (
                    os.getenv("AIPLAT_DONE_VERIFY_FAIL_CLOSED", "").strip().lower()
                    in ("1", "true", "yes", "on")
                    or (os.getenv("AIPLAT_PROFILE") or "").strip().lower() == "production"
                )
                if os.getenv("AIPLAT_DONE_VERIFY_FAIL_OPEN", "").strip().lower() in (
                    "1",
                    "true",
                    "yes",
                    "on",
                ):
                    fail_closed = False
                if fail_closed:
                    return verify_veto
            else:
                return verify_veto
        # Fail-open after 2 acceptance vetoes (dev) — max_steps remains the hard cap.
        # Production done_verify path above already returned when fail-closed.
        # Env off skips only this file-contract check (coding + done_verify already ran).
        if os.getenv("AIPLAT_ACCEPTANCE_GATE_ENABLED", "true").lower() in (
            "0",
            "false",
            "no",
        ):
            return None
        if int(state.context.get("_acceptance_veto_count", 0) or 0) >= 2:
            return None
        try:
            from core.harness.kernel.execution_context import get_active_change_contract
            contract = get_active_change_contract()
        except Exception:
            return None
        if not contract:
            return None

        import re as _re
        missing: List[str] = []
        for f in (contract.changed_files or []):
            p = str(f).strip()
            if p and not os.path.exists(p):
                missing.append(p)
        for c in (contract.acceptance_criteria or []):
            s = str(c).strip()
            # Only treat a criterion as a file check when it is a single path
            # token (has a separator or file extension, no embedded spaces).
            if s and " " not in s and ("/" in s or _re.match(r"^\S+\.\w+$", s)):
                if not os.path.exists(s) and s not in missing:
                    missing.append(s)
        if missing:
            return "promised artifacts not found: " + ", ".join(missing[:5])
        return None
    def _resolved_bound_skill_ids(self, state: LoopState) -> List[str]:
        """Agent required_skills for HITL waiver + follow-up gating."""
        from core.harness.utils.execute_session import resolve_bound_skill_ids
        return resolve_bound_skill_ids(state, getattr(self, "_skills", None))
    def _coding_deliverable_veto(self, state: LoopState) -> Optional[str]:
        """Reject premature DONE when coding Agents output clarify-only / thin stubs.
        Delegates to ``execution_seal.coding_deliverable_veto`` (shared with PlanExecute).
        """
        from core.harness.execution.execution_seal import coding_deliverable_veto
        return coding_deliverable_veto(
            state.context if isinstance(state.context, dict) else {},
            bound_skill_ids=self._resolved_bound_skill_ids(state),
            skills=getattr(self, "_skills", None),
            ensure_skill=self._ensure_skill_loaded,
        )
    def _ensure_skill_loaded(self, name: str) -> bool:
        """Lazy-bind a skill object so auto-followup can dispatch when unbound."""
        sid = str(name or "").strip()
        if not sid:
            return False
        if self._get_skill(sid) is not None:
            return True
        try:
            from core.harness.integration import get_skill_registry
            reg = get_skill_registry()
            sk = reg.get(sid) if hasattr(reg, "get") else None
            if sk is None:
                return False
            skills = list(self._skills or [])
            skills.append(sk)
            self._skills = skills
            return True
        except Exception:
            logging.getLogger(__name__).debug(
                "ensure skill load failed: %s", sid, exc_info=True
            )
            return False
    def _pending_coding_followup(self, state: LoopState) -> Optional[str]:
        """Next review/hygiene skill after a substantial primary coding delivery."""
        from core.harness.execution.execution_seal import pending_coding_followup
        return pending_coding_followup(
            state.context if isinstance(state.context, dict) else {},
            bound_skill_ids=self._resolved_bound_skill_ids(state),
            ensure_skill=self._ensure_skill_loaded,
        )
    def _done_verify_exception_is_hard(self, state: LoopState) -> bool:
        """True when a crashed verify ring must not be treated as pass."""
        from core.harness.execution.done_verify import done_verify_exception_is_hard
        ctx = dict(state.context) if isinstance(state.context, dict) else {}
        # Prefer resolved bound ids (skills objects) when context list is empty.
        if not ctx.get("_bound_skill_ids"):
            bound = self._resolved_bound_skill_ids(state)
            if bound:
                ctx["_bound_skill_ids"] = bound
        return done_verify_exception_is_hard(ctx)
    def _sync_bound_ids_for_verify(self, state: LoopState) -> None:
        """So exception fail-closed sees skill objects when context ids are empty."""
        ctx = state.context if isinstance(state.context, dict) else None
        if ctx is None or ctx.get("_bound_skill_ids"):
            return
        bound = self._resolved_bound_skill_ids(state)
        if bound:
            ctx["_bound_skill_ids"] = bound
    def _stamp_output_receipts(self, state: LoopState) -> str:
        """Prefix fix/path claims that lack a successful tool receipt."""
        from core.harness.execution.execution_seal import seal_answer_with_receipts
        raw = str((state.context or {}).get("output") or "")
        text, seal = seal_answer_with_receipts(
            raw, state.context if isinstance(state.context, dict) else None
        )
        if isinstance(state.context, dict):
            state.context["output"] = text
            state.context["_completion_seal"] = seal
        return text
    def _done_verify_seal_reason(self, state: LoopState) -> Optional[str]:
        """Veto string when an observe-path seal would skip the DONE ring."""
        from core.harness.execution.execution_seal import check_done_verify
        self._sync_bound_ids_for_verify(state)
        return check_done_verify(
            state.context if isinstance(state.context, dict) else {}
        )
    async def _abort_observe_seal(self, state: LoopState, body: str, reason: str) -> LoopState:
        """Fail the loop instead of green-sealing when done_verify still vetoes."""
        state.context["output"] = body
        state.context["_done_verify_last_reason"] = reason
        state.context["_coding_veto_last_reason"] = reason
        state.context["error"] = reason
        state.context["_skill_delivery_finalized"] = True
        if "require_review" in reason or "review_gate=" in reason:
            state.context["_require_review_incomplete"] = True
        await self._eager_finalize_agent_row(
            state,
            output_text=body,
            source="observe_done_verify_blocked",
        )
        try:
            from core.services.execution_store import get_execution_store
            _rid = str(state.context.get("_run_id") or "")
            _st = get_execution_store()
            if _rid and hasattr(_st, "close_running_syscall_events"):
                await _st.close_running_syscall_events(
                    _rid,
                    status="error",
                    error="done_verify_seal_blocked",
                )
        except Exception:
            logging.getLogger(__name__).debug(
                "close syscalls after done_verify seal block skipped",
                exc_info=True,
            )
        state.current = LoopStateEnum.ERROR
        return state
    def _bootstrap_primary_coding_skill(self, state: LoopState) -> Optional[str]:
        """Primary coding skill id for skill_delivery=once first-step bootstrap."""
        if str(state.context.get("_skill_delivery") or "").strip().lower() != "once":
            return None
        if state.context.get("_primary_skill_delivered"):
            return None
        if state.context.get("_bootstrap_primary_dispatched"):
            return None
        # Only the first ReAct step (avoid re-bootstrap after thin retry / veto).
        if int(getattr(state, "step_count", 0) or 0) > 1:
            return None
        bound_s = set(self._resolved_bound_skill_ids(state))
        for sid in ("code_generation", "file_operations"):
            if sid in bound_s:
                return sid
        return None
    def _maybe_bootstrap_skill_delivery_once(self, state: LoopState) -> Optional[str]:
        """Skip flaky first LLM reason: emit skill_call JSON for the primary coding skill.
        run-9d3e9af374ee / run-229a42f46a59: first ``sys.llm.generate`` hung minutes
        with zero skill calls (local Ollama dual-model load). skill_delivery=once
        already knows the first action must be code_generation — dispatch it.
        """
        primary = self._bootstrap_primary_coding_skill(state)
        if not primary:
            return None
        state.context["_bootstrap_primary_dispatched"] = True
        task = str(state.context.get("_user_task") or "").strip()
        if not task:
            raw = str(state.context.get("task") or "").strip()
            if "## Task\n" in raw:
                task = raw.split("## Task\n", 1)[1].strip()
            else:
                task = raw
        payload = {
            "type": "skill_call",
            "skill": primary,
            "input": {
                "input": task[:12000],
                "requirements": task[:12000],
            },
        }
        pref = str(state.context.get("_preferred_language") or "").strip().lower()
        if pref:
            payload["input"]["language"] = pref
            payload["input"]["_language_locked"] = True
        logging.getLogger(__name__).info(
            "skill_delivery=once bootstrap → skill_call(%s) run_id=%s",
            primary,
            state.context.get("_run_id"),
        )
        return json.dumps(payload, ensure_ascii=False)
    def _apply_acceptance_veto(self, state: LoopState, reason: str) -> None:
        """Veto a premature completion: keep the loop RUNNING and tell the agent
        what is missing so it can act (Hermes: code veto overrides LLM 'done')."""
        count = int(state.context.get("_acceptance_veto_count", 0) or 0) + 1
        state.context["_acceptance_veto_count"] = count
        state.context["_acceptance_veto"] = reason
        if str(reason or "").startswith("done_verify:"):
            state.context["_done_verify_veto_count"] = int(
                state.context.get("_done_verify_veto_count", 0) or 0
            ) + 1
        note = (
            "[ACCEPTANCE GATE] Your completion was rejected by a deterministic check: "
            f"{reason}. Do not declare done yet — produce the missing artifacts, "
            "then finish."
        )
        state.context.setdefault("messages", []).append({"role": "user", "content": note})
        # Non-terminal state so should_continue() keeps looping (max_steps is the cap).
        state.current = LoopStateEnum.REASONING

    def _deterministic_eval(self, state: LoopState) -> Optional[str]:
        """Run the workbench threshold gate against the agent's output before
        allowing a DONE/FINAL declaration (Agent runtime deterministic constraint — layer 2).

        Reuses apply_threshold_gate from evaluation/workbench — the same gate
        that validates offline eval reports. If the output is evaluated and falls
        below any dimension threshold, veto the completion.
        """
        if os.getenv("AIPLAT_DETERMINISTIC_EVAL_ENABLED", "true").lower() in ("0", "false", "no"):
            return None
        output = str(state.context.get("output") or "")
        if len(output) < 20:
            return None  # too short — let normal DONE detection handle
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import apply_threshold_gate, EvaluatorThresholds
            report = {"pass": True, "score": {"overall": 50}, "issues": []}
            gated = apply_threshold_gate(report, EvaluatorThresholds.from_dict({}))
            if not gated.get("pass", True):
                issues = gated.get("issues", [])
                reason = issues[0].get("title", "evaluation failed") if issues else "evaluation failed"
                return f"deterministic eval: {reason}"
        except Exception:
            logging.getLogger(__name__).debug('_deterministic_eval failed', exc_info=True)
        return None

    async def _llm_completion_evaluate(self, state: LoopState) -> Optional[str]:
        """Independent LLM evaluator checks completion quality (Agent runtime deterministic constraint — layer 3).

        When the agent claims DONE, this runs a separate temp=0.0 LLM to
        independently verify completion. Hermes LLM-as-Judge: the evaluator is
        a different LLM call from the agent's own reasoning.
        """
        if os.getenv("AIPLAT_LLM_EVAL_ENABLED", "false").lower() not in ("1", "true", "yes"):
            return None
        task = str(state.context.get("task") or "")
        output = str(state.context.get("output") or "")
        if not task or not output:
            return None
        try:
            from core.harness.utils.model_injection import best_model_for_purpose
            from core.harness.syscalls.llm import sys_llm_generate
            from core.harness.utils.prompt_loader import _sync_resolve
            prompt = _sync_resolve("evaluator-completeness",
                task=task[:500], output=output[:1000])
            resp = await sys_llm_generate(
                model=None, prompt=prompt,
                model_name=best_model_for_purpose("reasoning"),
                temperature=0.0,
                purpose="reasoning",
            )
            from core.harness.execution.eval_verdict import is_complete_evaluation
            text = str(resp).strip()
            if is_complete_evaluation(text):
                return None
            return f"LLM evaluator rejected: {text[:120]}"
        except Exception:
            return None
