"""ReAct learning / memory side-effects（从 _facade 迁出，Phase 2）。

职责：交互落库、AutoLearner、CMM/Experience、用户事实抽取。
非目标：step 主循环、skill/tool dispatch、acceptance/done_verify、routing。
"""
from __future__ import annotations

import logging
from typing import Any

from core.harness.interfaces.loop import LoopState
from core.harness.knowledge.domain_router import DomainRouter


class ReActLearningMixin:
    """ReActLoop 的学习 / 记忆副作用 mixin。"""

    async def _try_save_interaction(self, state: LoopState, user_msg: str, assistant_msg: str) -> None:
        """Persist interaction to MemoryManager for cross-turn context building."""
        try:
            from core.harness.memory.manager import get_memory_manager
            ns = state.context.get("_agent_namespace", "default")
            mgr = get_memory_manager(namespace=ns)
            if mgr:
                # Normalize: if caller passes message list, extract last user/assistant
                if isinstance(user_msg, list):
                    _user = next((m.get("content","") for m in reversed(user_msg) if m.get("role")=="user"), "")
                    user_msg = _user
                if isinstance(assistant_msg, list):
                    assistant_msg = str(assistant_msg[-1].get("content","")) if assistant_msg else ""
                user_msg = str(user_msg or "")
                assistant_msg = str(assistant_msg or "")
                if not user_msg or not assistant_msg:
                    return
                # Classify stability: "high" (decision/recommendation → SQLite),
                # "medium" (normal conversation), "low" (tool call → Working only)
                stability = "medium"
                low = assistant_msg.lower()
                if any(w in low for w in ("approved", "rejected", "recommend", "decision", "agree")):
                    stability = "high"
                elif any(w in low for w in ("tool_output", "executed successfully", "result:", "exit 0", "pass_rate")):
                    stability = "low"
                await mgr.save_interaction(
                    user_message=user_msg,
                    assistant_message=assistant_msg,
                    stability=stability,
                )
                # Capture high-stability interactions to semantic memory
                # for cross-session retrieval (P1-6: previously unwired).
                if stability == "high":
                    try:
                        await mgr.capture_to_semantic(
                            key=f"loop:{state.context.get('_run_id') or 'na'}:{state.step_count}",
                            content=f"User: {user_msg[:500]}\nAssistant: {assistant_msg[:500]}",
                            metadata={"source": "loop_interaction"},
                        )
                    except Exception:
                        logging.getLogger("harness.loop").warning("Semantic capture skipped", exc_info=True)
            # Feed into ProductionFeedbackLoop for analytics (P3-3 wiring)
            try:
                from core.harness.feedback_loops.prod import get_production_feedback
                pfb = get_production_feedback()
                if pfb:
                    await pfb.record(
                        session_id=state.context.get("session_id") or DomainRouter.default_session(),
                        feedback_type="interaction",
                        content={"user": user_msg[:500], "assistant": assistant_msg[:500]},
                        metadata={"stability": stability},
                    )
            except Exception as e:
                logging.warning(str(e), exc_info=True)
            # Feed interaction into local feedback loop (P1-7 wiring)
            try:
                from core.harness.feedback_loops.local import get_local_feedback, FeedbackLevel, FeedbackType
                fb = get_local_feedback()
                if fb:
                    fb.emit(
                        FeedbackLevel.INFO, FeedbackType.STATE_CHANGE,
                        source="save_interaction",
                        content={"user": user_msg[:500], "assistant": assistant_msg[:500], "stability": stability})
            except Exception as e:
                logging.warning(str(e), exc_info=True)
            # §5.94: Emotion tracking — cross-session emotional state analysis
            try:
                from core.harness.security.emotion_tracker import get_emotion_tracker
                tracker = get_emotion_tracker()
                tenant = state.context.get("tenant_id") or DomainRouter.default_tenant()
                sid = state.context.get("session_id") or DomainRouter.default_session()
                duration = state.context.get("_loop_duration_s", 0.0)
                import asyncio as _asyncio
                _asyncio.ensure_future(tracker.track(
                    session_id=sid,
                    messages=[
                        {"role": "user", "content": user_msg},
                        {"role": "assistant", "content": assistant_msg},
                    ],
                    tenant_id=tenant,
                    session_duration_s=duration,
                ))
            except Exception:
                logging.getLogger(__name__).debug('_try_save_interaction failed', exc_info=True)
        except Exception as e:
            logging.warning(str(e), exc_info=True)

        # Fire-and-forget: trigger self-learning if interaction indicates failure
        try:
            import asyncio as _asyncio
            _asyncio.ensure_future(self._try_trigger_auto_learner(state, user_msg, assistant_msg, stability))
        except Exception:
            logging.getLogger(__name__).debug('code failed', exc_info=True)

        # Persist task_type for SFT data pipeline stratified sampling
        task_type = str(state.context.get("task_type") or "")
        if task_type:
            try:
                from core.services.execution_store import get_execution_store
                store = get_execution_store()
                run_id = str(state.context.get("_run_id") or state.context.get("run_id") or "")
                if run_id and hasattr(store, 'set_meta'):
                    await store.set_meta(run_id, "task_type", task_type)
            except Exception:
                logging.getLogger(__name__).debug('code failed', exc_info=True)

        # CMM + ExperienceVector: extract patterns and store experience from this run
        try:
            import asyncio as _asyncio2
            _asyncio2.ensure_future(self._try_feed_learning_pipeline(state, user_msg, assistant_msg, stability))
        except Exception:
            logging.getLogger(__name__).debug('code failed', exc_info=True)

    async def _try_trigger_auto_learner(
        self, state: LoopState, user_msg: str, assistant_msg: str, stability: str
    ) -> None:
        """Trigger AutoLearner when interaction indicates agent failure.

        Detects error patterns in assistant responses (not normal conversation)
        and feeds them into the self-learning pipeline. Non-blocking.
        """
        # Only trigger on low-stability (tool errors) or explicit error indicators
        text = assistant_msg.lower()
        error_markers = [
            "error:", "failed:", "traceback", "exception:",
            "cannot", "unable to", "not found", "permission denied",
            "timeout", "refused", "invalid", "unsupported",
            "no such file", "command not found",
        ]
        has_error = any(m in text for m in error_markers)
        is_severe = len(text) < 200 and has_error  # Short messages with errors = likely failure

        if not has_error and stability != "low":
            return

        # Extract context for AutoLearner
        agent_id = str(state.context.get("_agent_id") or state.context.get("agent_id") or "")
        run_id = str(state.context.get("_run_id") or state.context.get("run_id") or "")
        task = str(state.context.get("task") or user_msg[:200])
        action_reason = str(state.context.get("_last_action_reason", ""))

        # Build rich error description
        error_desc = (
            f"[AutoLearner] Agent failure detected\n"
            f"  agent={agent_id}, run_id={run_id}\n"
            f"  stability={stability}, severe={is_severe}\n"
            f"  reason={action_reason}\n"
            f"  response={assistant_msg[:300]}"
        )

        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import get_auto_learner
            learner = get_auto_learner()

            # Generate SkillDraft from this failure
            draft = learner.analyze_failure(
                error=assistant_msg[:500],
                agent_id=agent_id,
                run_id=run_id,
                task=task,
                suggested_fix="",
            )

            # Auto-simulate if confidence is high enough
            if draft.confidence >= 0.7:
                try:
                    pass_rate = await learner.simulate(draft)
                except Exception:
                    pass_rate = -1  # Simulator unavailable

            # Rejected edit buffer: if simulation failed, record rejection pattern
            if draft.confidence < 0.5 or (draft.confidence >= 0.7 and 'pass_rate' in dir() and pass_rate >= 0 and pass_rate < 0.8):
                learner.record_rejection(draft)
                logging.getLogger("harness.learning").debug(
                    "AutoLearner: draft '%s' rejected (simulated_pass_rate=%.2f), buffered", draft.name,
                    pass_rate if 'pass_rate' in dir() and pass_rate > 0 else 0.0,
                )
                # Don't submit rejected drafts
            else:
                # Submit for review (even without simulation, admin can review)
                learner.submit_for_review(draft)

            logging.getLogger("harness.learning").info(
                "AutoLearner: generated SkillDraft '%s' from run_id=%s, confidence=%.2f",
                draft.name, run_id, draft.confidence,
            )
        except Exception:
            logging.getLogger("harness.learning").debug(
                "AutoLearner skipped (non-critical)", exc_info=True
            )

        # CMM PatternAccumulator: extract tool-call fingerprints from this failure
        try:
            from core.harness.memory.pattern_accumulator import get_pattern_accumulator
            pa = get_pattern_accumulator()
            tenant_id = str(state.context.get("tenant_id", ""))
            await pa.extract_from_failure(
                run_id=run_id,
                error_context={"error": assistant_msg[:300], "agent_id": agent_id},
                tenant_id=tenant_id,
            )
        except Exception:
            logging.getLogger(__name__).debug('code failed', exc_info=True)

        # ExperienceVector: store this failure for future semantic retrieval
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import get_experience_cache
            cache = get_experience_cache()
            summary = f"[{agent_id}] {assistant_msg[:300]}"
            await cache.store(run_id=run_id, summary=summary, label="failure")
        except Exception:
            logging.getLogger(__name__).debug('code failed', exc_info=True)

    async def _try_trigger_auto_learner_from_exception(
        self, state: LoopState, exc: Exception, stop_reason: str
    ) -> None:
        """Trigger AutoLearner from unhandled loop exception (always fires, fire-and-forget)."""
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import get_auto_learner
            learner = get_auto_learner()

            agent_id = str(state.context.get("_agent_id") or state.context.get("agent_id") or "")
            run_id = str(state.context.get("_run_id") or state.context.get("run_id") or "")
            task = str(state.context.get("task") or "")
            error_msg = f"{type(exc).__name__}: {exc}"

            draft = learner.analyze_failure(
                error=error_msg[:500],
                agent_id=agent_id,
                run_id=run_id,
                task=task,
                suggested_fix="",
            )
            learner.submit_for_review(draft)

            logging.getLogger("harness.learning").warning(
                "AutoLearner: generated SkillDraft '%s' from exception run_id=%s reason=%s",
                draft.name, run_id, stop_reason,
            )
        except Exception:
            logging.getLogger("harness.learning").debug(
                "AutoLearner exception handler skipped", exc_info=True
            )

        # CMM + ExperienceVector: feed exception to learning pipeline
        try:
            from core.harness.memory.pattern_accumulator import get_pattern_accumulator
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import get_experience_cache
            run_id = str(state.context.get("_run_id") or state.context.get("run_id") or "")
            agent_id = str(state.context.get("_agent_id") or state.context.get("agent_id") or "")
            tenant_id = str(state.context.get("tenant_id", ""))

            pa = get_pattern_accumulator()
            await pa.extract_from_failure(
                run_id=run_id,
                error_context={"error": str(exc)[:300], "agent_id": agent_id},
                tenant_id=tenant_id,
            )

            cache = get_experience_cache()
            await cache.store(
                run_id=run_id,
                summary=f"[{agent_id}] Exception: {exc}",
                label="exception",
            )
        except Exception:
            logging.getLogger(__name__).debug('_try_trigger_auto_learner_from_exception failed', exc_info=True)

    async def _try_feed_learning_pipeline(
        self, state: LoopState, user_msg: str, assistant_msg: str, stability: str
    ) -> None:
        """Feed every interaction into CMM PatternAccumulator and ExperienceVector.

        Successful runs build pattern memory; failures feed both pattern memory
        and experience cache for semantic retrieval by AutoLearner.
        Non-blocking — called via ensure_future.
        """
        run_id = str(state.context.get("_run_id") or state.context.get("run_id") or "")
        agent_id = str(state.context.get("_agent_id") or state.context.get("agent_id") or "")
        tenant_id = str(state.context.get("tenant_id", ""))

        # ── PatternAccumulator: extract tool-call fingerprints ──
        try:
            from core.harness.memory.pattern_accumulator import get_pattern_accumulator
            pa = get_pattern_accumulator()
            await pa.extract_from_run(run_id=run_id, tenant_id=tenant_id)
        except Exception:
            logging.getLogger(__name__).debug('_try_feed_learning_pipeline failed', exc_info=True)

        # ── ExperienceVector: store this interaction ──
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import get_experience_cache
            cache = get_experience_cache()
            label = "failure" if stability == "low" else "success"
            summary = f"[{agent_id}] User: {user_msg[:150]} | Agent: {assistant_msg[:150]}"
            await cache.store(run_id=run_id, summary=summary, label=label)
        except Exception:
            logging.getLogger(__name__).debug('_try_feed_learning_pipeline failed', exc_info=True)

        # ── SkillOpt: dual-channel analysis — analyze successful trajectories too ──
        if stability != "low" and assistant_msg:
            try:
                # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
                from core.api.core_facade import get_auto_learner
                learner = get_auto_learner()
                task = str(state.context.get("task") or user_msg[:200])
                learner.analyze_success(
                    task=task, agent_id=agent_id,
                    run_id=run_id, trajectory_summary=assistant_msg[:500],
                )
            except Exception:
                logging.getLogger(__name__).debug('_try_feed_learning_pipeline failed', exc_info=True)

        # ── MetaClaw: compare success vs failure for this agent's tasks ──
        try:
            from core.harness.memory.pattern_accumulator import get_pattern_accumulator
            pa = get_pattern_accumulator()
            await pa.compare_success_failure(intent=agent_id)
        except Exception:
            logging.getLogger(__name__).debug('_try_feed_learning_pipeline failed', exc_info=True)

        # ── PatternCache: store execution pattern for future skip-stage optimization ──
        try:
            from core.harness.execution.pattern_cache import get_pattern_cache
            pcache = get_pattern_cache()
            task_type = str(state.context.get("task_type") or "")
            await pcache.store(
                domain_id=agent_id,
                query=user_msg,
                execution_path={
                    "task_type": task_type,
                    "stability": stability,
                },
                success=(stability != "low"),
            )
        except Exception:
            logging.getLogger(__name__).debug('_try_feed_learning_pipeline failed', exc_info=True)

    async def _try_extract_user_facts(self, state: LoopState, user_msg: str) -> None:
        u"""L3: Auto-extract structured facts from user messages.

        Detects patterns like "my budget is X", "my name is Y" and updates LearnerProfile.
        Mimics ChatGPT's "Memory updated" behavior.
        """
        import re, logging
        try:
            user_msg_str = str(user_msg) if not isinstance(user_msg, str) else user_msg
            facts = {}
            from core.harness.utils.zh_language import FACT_BUDGET_RE, FACT_NAME_RE, FACT_GOAL_RE
            budget_match = re.search(FACT_BUDGET_RE, user_msg_str)
            if budget_match:
                facts["budget"] = int(budget_match.group(1))

            name_match = re.search(FACT_NAME_RE, user_msg_str)
            if name_match:
                facts["name"] = name_match.group(1)

            goal_match = re.search(FACT_GOAL_RE, user_msg_str)
            if goal_match and len(goal_match.group(1)) > 3:
                facts["goals"] = goal_match.group(1).strip()

            if facts:
                # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
                from core.api.core_facade import (
                    load_learner_profile, save_learner_profile,
                )
                learner_id = state.context.get("_user_id", state.context.get("_agent_id", "user"))
                profile = load_learner_profile(learner_id)
                if profile:
                    changed = False
                    for k, v in facts.items():
                        if hasattr(profile, k):
                            setattr(profile, k, v)
                            changed = True
                    if changed:
                        save_learner_profile(profile)
                        logging.getLogger("harness.loop").info(
                            "Memory updated: %s → %s", learner_id, str(facts),
                        )
        except Exception as e:
            logging.warning(str(e), exc_info=True)

