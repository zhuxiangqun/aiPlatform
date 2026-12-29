"""
StageRunner — adapts a PipelineStageConfig into a ReActLoop run.

Phase A: Each generic pipeline stage delegates to ReActLoop.run() instead of
the engine's own _call_llm / _parse_output path.  Code-gen and test-runner
stages are not yet migrated (they use non-prompt-based execution).

Design principle (CLAUDE.md §5.22):
  LangGraph = transparency layer (node graph, checkpointing, visualization)
  Harness   = execution layer (ReActLoop, syscalls, hooks, token management)

This module is the bridge between the Builder pipeline config and the generic
Harness execution engine.
"""

from __future__ import annotations
import asyncio
import logging

from typing import Any, Dict, List, Optional

from core.harness.execution.loop import PlanExecuteLoop, ReActLoop
from core.harness.interfaces.loop import LoopConfig, LoopState, LoopStateEnum
from core.schemas_builder import PipelineStageConfig


class StageRunner:
    """StageRunner。"""
    def __init__(self, model=None, tools=None, skills=None, stage=None, pipeline_config=None):
        """初始化。

        Args:
            model: 模型名。
            tools: tools 参数。
            skills: skills 参数。
            stage: stage 参数。
            pipeline_config: pipeline_config 参数。
        """
        self._model = model
        self._tools = tools or []
        self._skills = skills or []
        self._stage = stage
        self._config = pipeline_config

    def _resolve_skills(self, stage=None) -> List[Any]:
        s = stage if stage is not None else self._stage
        if not s:
            return self._load_global_skills(self._skills or [])
        required = getattr(s, 'required_skills', None) or []
        if not required:
            return self._skills or []
        return self._load_global_skills(self._skills or [], filter_names=required)

    def _resolve_tools(self, override: Optional[List[str]] = None) -> List[Any]:
        if override is not None:
            return self._load_global_tools(override)
        if not self._stage:
            return self._load_global_tools(self._tools)
        if self._tools:
            return self._tools
        return self._load_global_tools(self._tools)

    def resolve_stage_loop_type(self, stage: Any = None, state: Optional[Dict[str, Any]] = None) -> str:
        """Honor pipeline/workspace ``loop_type`` and ``architecture_profile``.

        Args:
            stage: stage 参数。
            state: state 参数。
        """
        s = stage if stage is not None else self._stage
        raw = "react"
        if self._config is not None:
            raw = str(getattr(self._config, "loop_type", "") or raw)
        if isinstance(state, dict) and str(state.get("_loop_type") or "").strip():
            raw = str(state.get("_loop_type"))
        ap = str(getattr(s, "architecture_profile", "") or "").strip().lower() if s is not None else ""
        if ap == "plan_execute":
            raw = "plan_execute"
        elif ap in ("react_tools", "oneshot", "reflect_loop"):
            raw = "react"
        key = raw.strip().lower().replace("-", "_")
        chosen = "plan_execute" if key in ("plan", "plan_execute") else "react"
        dv = getattr(s, "done_verify", None) if s is not None else None
        if not isinstance(dv, dict) and isinstance(state, dict):
            dv = state.get("_done_verify")
        if isinstance(dv, dict) and dv.get("require_review"):
            return "react"
        return chosen

    def _resolve_tools_selective(self, prompt: str, override: Optional[List[str]] = None) -> List[Any]:
        """Resolve tools with semantic selection (reduces token cost)."""
        tools = self._resolve_tools(override=override)
        try:
            from core.harness.execution.tool_selector import get_tool_selector
            selector = get_tool_selector()
            return selector.select(prompt, tools)
        except Exception:
            return tools

    @staticmethod
    def _load_global_skills(fallback: List[Any], filter_names: List[str] = None) -> List[Any]:
        try:
            # Pre-filter: if active toolset disallows skills, return empty list
            from core.harness.kernel.execution_context import get_active_workspace_context
            from core.harness.tools.toolsets import resolve_toolset
            ws = get_active_workspace_context()
            active_t = getattr(ws, 'toolset', None) if ws else None
            if active_t:
                policy = resolve_toolset(str(active_t))
                if not policy.skills_allowed:
                    return []

            from core.harness.integration import _ensure_di
            from core.api.facades.skill_tool_facade import get_skill_registry as _import_skill_reg
            di = _ensure_di(); reg = di.resolve("SkillRegistry") if di else _import_skill_reg(); reg = reg() if callable(reg) else reg
            if filter_names:
                return [reg.get(name) for name in filter_names if reg.get(name) is not None]
            names = reg.list_skills()
            return [reg.get(name) for name in names if reg.get(name) is not None]
        except Exception:
            return fallback or []

    @staticmethod
    def _load_global_tools(fallback: List[Any]) -> List[Any]:
        try:
            # DI: using harness-level tool registry resolver
            from core.harness.integration import _resolve_tool_registry; reg = _resolve_tool_registry()
            names = reg.list_tools()
            tools = [reg.get(name) for name in names if reg.get(name) is not None]
            # Pre-filter by active toolset to reduce selector computation
            try:
                from core.harness.kernel.execution_context import get_active_workspace_context
                from core.harness.tools.toolsets import resolve_toolset, is_tool_allowed
                ws = get_active_workspace_context()
                active_t = getattr(ws, 'toolset', None) if ws else None
                if active_t:
                    policy = resolve_toolset(str(active_t))
                    tools = [t for t in tools if is_tool_allowed(policy, getattr(t, 'name', ''))[0]]
            except Exception as e:
                logging.warning(str(e), exc_info=True)
            return tools
        except Exception:
            return fallback or []

    async def run(self, prompt: str, state: Dict[str, Any], stage=None, tools: Optional[List[str]] = None) -> str:
        """Execute one stage via ReActLoop and return the LLM response text.

        This replaces engine._call_llm() for generic pipeline stages.
        The ReActLoop handles: token tracking, hook firing, error recovery,
        and message guard (injection detection).

        Args:
            tools: Per-stage tool whitelist. Overrides __init__ tools when provided.
                   Used by dual-engine to inject stage-specific tools for agent backend.
        """
        # Use per-stage config if provided (Issue 1 fix: per-stage model/skill filtering)
        s = stage if stage is not None else self._stage
        # Determine model_name from stage config or purpose-based routing
        model_name = ""
        _stage_purpose = "agent"
        if s:
            try:
                from core.harness.execution.generation_protocol import resolve_stage_purpose

                _stage_purpose = resolve_stage_purpose(s) or "agent"
            except Exception:
                logging.getLogger(__name__).debug(
                    "StageRunner resolve_stage_purpose failed", exc_info=True
                )
                _stage_purpose = "agent"
            if s.model:
                model_name = s.model
            elif s.generate_test_plan and not str(
                getattr(s, "skill_model_purpose", "") or ""
            ).strip():
                from core.harness.utils.model_injection import best_model_for_purpose
                model_name = best_model_for_purpose("agent")
        if not model_name:
            from core.harness.utils.model_injection import best_model_for_purpose
            # 唯一选模入口：purpose → best_model_for_purpose → infra ModelManager
            model_name = best_model_for_purpose(_stage_purpose)
        max_steps = getattr(self._config, 'max_steps_per_stage', 10) if self._config else 1
        # max_tokens: per-stage token budget, derived from pipeline config
        raw_budget = getattr(self._config, 'max_tokens_per_run', 100000) if self._config else 100000
        try:
            total_budget = int(raw_budget) if not isinstance(raw_budget, dict) else 100000
        except (TypeError, ValueError):
            total_budget = 100000
        stage_count = max(len(getattr(self._config, 'stages', [])) if self._config else 1, 1)
        import os as _os
        stage_token_min = int(_os.getenv("AIPLAT_STAGE_TOKEN_MIN", "4096"))
        stage_token_max = int(_os.getenv("AIPLAT_STAGE_TOKEN_MAX", "32768"))
        max_tokens = max(stage_token_min, min(total_budget // stage_count, stage_token_max))
        # P1-3: 前序 stage 未用完的预算动态分配给当前 stage
        tokens_bonus = int(state.get("_tokens_bonus", 0) or 0)
        if tokens_bonus > 0:
            max_tokens += tokens_bonus
        # Coding defaults (incl. autoreview bind for require_review) must run
        # before skill resolve — otherwise follow-up stays unbound and DONE hangs.
        if s is not None:
            try:
                from core.schemas_builder import apply_coding_stage_defaults

                apply_coding_stage_defaults(s)
            except Exception:
                logging.getLogger(__name__).debug(
                    "stage_runner coding defaults pre-resolve skipped", exc_info=True
                )
                _pre_dv = getattr(s, "done_verify", None)
                _pre_ctx = {
                    "_done_verify": dict(_pre_dv) if isinstance(_pre_dv, dict) else {},
                    "_bound_skill_ids": list(
                        state.get("_bound_skill_ids")
                        or getattr(s, "required_skills", None)
                        or []
                    ),
                    "_skill_delivery": str(
                        getattr(s, "skill_delivery", "") or state.get("_skill_delivery") or ""
                    ),
                }
                _file = bool(getattr(s, "uses_file_output", False)) or bool(
                    state.get("uses_file_output")
                )
                _sop = bool(getattr(s, "refactor_sop", False)) or bool(state.get("refactor_sop"))
                from core.harness.execution.done_verify import done_verify_exception_is_hard

                if _file or _sop or done_verify_exception_is_hard(_pre_ctx):
                    _pre_err = (
                        "done_verify: coding defaults failed "
                        "(exception; fail-closed for coding/review)"
                    )
                    state["_done_verify_last_reason"] = _pre_err
                    return f"STAGE_ERROR: {_pre_err}"
        skills = self._resolve_skills(stage=s)
        # Auto-skill filter from routing classifier (v2.4): restrict to high-confidence suggestions
        auto_filter = state.get("_auto_skill_filter")
        if auto_filter and isinstance(auto_filter, list) and len(auto_filter) > 0:
            prev_count = len(skills)
            skills = [sk for sk in skills if getattr(sk, 'name', str(sk)) in auto_filter]
            logging.info("auto_skill_filter_applied", extra={
                "filtered_from": prev_count, "filtered_to": len(skills), "filter": auto_filter,
            })
        tools = self._resolve_tools_selective(prompt, override=tools)
        loop_type = self.resolve_stage_loop_type(s, state if isinstance(state, dict) else None)
        loop_cls = PlanExecuteLoop if loop_type == "plan_execute" else ReActLoop
        # Why: stage-operation 常把 best_model_for_purpose() 字符串塞进 StageRunner；
        # 无 .generate 的 str 不能当 adapter。此处只提升为 model_name，adapter 由
        # ReActLoop/inference → LLM syscall 创建（langgraph 层禁止直建 adapter /
        # 直呼 syscall，否则撞 §5.5 与 arch-pattern 双向门禁）。
        _loop_model = self._model
        if _loop_model is not None and not (
            hasattr(_loop_model, "generate") and callable(getattr(_loop_model, "generate", None))
        ):
            if isinstance(_loop_model, str) and _loop_model.strip() and not model_name:
                model_name = _loop_model.strip()
            _loop_model = None
        if model_name:
            # 为什么：PipelineEngine 常注入 purpose=agent 的 adapter；阶段须按 model_name 重选
            _loop_model = None
        if not model_name:
            try:
                from core.harness.utils.model_injection import best_model_for_purpose

                model_name = best_model_for_purpose(_stage_purpose) or ""
            except Exception:
                logging.getLogger(__name__).debug(
                    "StageRunner fallback model name resolve failed", exc_info=True
                )
                model_name = ""
        self._model = _loop_model
        loop = loop_cls(
            config=LoopConfig(
                max_steps=max_steps,
                max_tokens=max_tokens,
                model_name=model_name,
            ),
            model=_loop_model,
            tools=tools,
            skills=skills,
        )

        # Read system_prompt from incoming state (set by run_workspace_agent)
        ctx = state.get("context") if isinstance(state.get("context"), dict) else {}
        sys_prompt = state.get("_sys_prompt") or ctx.get("system_prompt", "")

        loop_state = LoopState(
            current=LoopStateEnum.INIT,
            context={
                "task": prompt,
                "system_prompt": sys_prompt,
                "_sys_prompt": sys_prompt,
                # Why: self-correct / 子调用读 context["model"]；缺省会带着空模型名走 LLM 路径
                "model": model_name,
                "messages": [],
                "_session_id": str(state.get("session_id", "")),
                "_run_id": str(state.get("_run_id", "")),
                "_trace_id": str(state.get("_trace_id", "")),
                "_user_id": "system",
                "_coding_policy_profile": str(state.get("_coding_policy_profile") or "off"),
                "_skip_claude_md": bool(state.get("_skip_claude_md")),
                "_agent_id": state.get("_agent_id") or (str(s.agent_id or s.id) if s else ""),
                "_agent_namespace": str(s.agent_id or s.id) if s else "",
                "_shared_state_board": state.get("_shared_state_board", []),
                "_llm_purpose": _stage_purpose,
                "skill_model_purpose": _stage_purpose,
                "_enable_query_rewrite": (
                    False
                    if s and bool(getattr(s, "uses_file_output", False))
                    else bool(
                        state.get("_enable_query_rewrite")
                        if "_enable_query_rewrite" in state
                        else (getattr(s, "enable_query_rewrite", False) if s else False)
                    )
                ),
                "_max_consecutive_llm_failures": getattr(s, 'max_consecutive_llm_failures', 3),
                "_knowledge_bases": getattr(s, 'knowledge_bases', []) if s else [],
                "_bound_skill_ids": list(
                    state.get("_bound_skill_ids")
                    or [
                        str(getattr(sk, "name", None) or getattr(getattr(sk, "_config", None), "name", "") or "").strip()
                        for sk in (skills or [])
                        if str(getattr(sk, "name", None) or getattr(getattr(sk, "_config", None), "name", "") or "").strip()
                    ]
                ),
                "_skill_delivery": str(state.get("_skill_delivery") or ""),
                # Prefer the raw user task for skill_call input (not SOP+hint wrapper).
                "_user_task": str(
                    state.get("_user_task")
                    or (ctx.get("task") if isinstance(ctx, dict) else "")
                    or ""
                ),
                "_execute_input": state.get("_execute_input")
                if isinstance(state.get("_execute_input"), dict)
                else {},
                # AGENT.md preferred_language → code_generation language lock
                # (must reach LoopState or inject is a no-op; run-ef47960fdfac).
                "_preferred_language": str(state.get("_preferred_language") or "").strip().lower(),
                # 为什么：同一 dict 引用挂到 ReAct，LLM/Skill BudgetLedger 才能写 stage_tokens
                "_pipeline_state": state,
            },
        )
        # Seed pipeline overlay so inject failure cannot drop an existing config.
        _seed_dv = state.get("_done_verify")
        if isinstance(_seed_dv, dict) and _seed_dv:
            loop_state.context["_done_verify"] = dict(_seed_dv)
        # Completion-standard preflight first — may inject default ## FILE: onto stage.
        try:
            from core.harness.execution.done_verify import missing_completion_standard_reason

            _std_veto = missing_completion_standard_reason(s)
        except Exception:
            logging.getLogger(__name__).debug(
                "completion standard preflight skipped", exc_info=True
            )
            _uses_file = bool(getattr(s, "uses_file_output", False) if s else False) or bool(
                state.get("uses_file_output")
            )
            if _uses_file:
                _std_veto = (
                    "done_verify: completion-standard preflight failed "
                    "(exception; fail-closed for file-output stages)"
                )
            else:
                _std_veto = None
        if _std_veto:
            state["_done_verify_last_reason"] = _std_veto
            state["_completion_standard_blocked"] = True
            loop_state.context["_done_verify_last_reason"] = _std_veto
            return _std_veto

        # DONE Verify ring — inject once after defaults (keeps workspace state overlay).
        try:
            from core.harness.execution.done_verify import build_done_verify_config
            from core.schemas_builder import apply_coding_stage_defaults

            if s is not None:
                apply_coding_stage_defaults(s)
            _qg = (getattr(s, "quality_gate", None) if s else None) or state.get("quality_gate") or {}
            _eo = (getattr(s, "expected_outcomes", None) if s else None) or state.get("expected_outcomes") or []
            _rg = str((getattr(s, "review_gate", None) if s else None) or state.get("review_gate") or "")
            _stage_dv = getattr(s, "done_verify", None) if s else None
            _ov = dict(_stage_dv) if isinstance(_stage_dv, dict) and _stage_dv else None
            if _ov is None and isinstance(state.get("_done_verify"), dict):
                _ov = dict(state.get("_done_verify") or {})
            if _ov is None and isinstance(state.get("done_verify"), dict):
                _ov = dict(state.get("done_verify") or {})
            if _ov is None:
                _ov = {}
            if bool(getattr(s, "tdd_enforce", False) if s else False) or bool(
                state.get("tdd_enforce")
            ):
                _ov.setdefault("require_tdd", True)
            # Belt-and-suspenders: expand refactor_sop even if done_verify was a light overlay.
            _sop = bool(getattr(s, "refactor_sop", False) if s else False) or bool(
                state.get("refactor_sop")
            )
            if _sop:
                for _k in (
                    "require_tdd",
                    "require_diagnosis",
                    "require_refactor_plan",
                    "require_dependency_map",
                    "require_rollback_checkpoint",
                    "require_rollback_command",
                    "require_feature_flag",
                    "require_review",
                ):
                    _ov.setdefault(_k, True)
            loop_state.context["_done_verify"] = build_done_verify_config(
                quality_gate=_qg if isinstance(_qg, dict) else {},
                expected_outcomes=list(_eo) if isinstance(_eo, list) else [],
                done_verify=_ov or None,
                review_gate=_rg,
            )
            loop_state.context["quality_gate"] = _qg if isinstance(_qg, dict) else {}
            loop_state.context["expected_outcomes"] = list(_eo) if isinstance(_eo, list) else []
            _schema = getattr(s, "output_schema", None) if s else None
            if isinstance(_schema, dict) and _schema:
                loop_state.context["output_schema"] = _schema
            loop_state.context["review_gate"] = _rg
            # SOP Step 5: keep bound ids + skill objects aligned with require_review.
            _dv_cfg = loop_state.context.get("_done_verify")
            if isinstance(_dv_cfg, dict) and _dv_cfg.get("require_review"):
                _bound = list(loop_state.context.get("_bound_skill_ids") or [])
                if "autoreview" not in _bound:
                    _bound.append("autoreview")
                    loop_state.context["_bound_skill_ids"] = _bound
                try:
                    _ar_ok = bool(loop._ensure_skill_loaded("autoreview"))
                except Exception:
                    logging.getLogger(__name__).debug(
                        "stage_runner autoreview ensure skipped", exc_info=True
                    )
                    _ar_ok = False
                if not _ar_ok:
                    _ar_err = (
                        "done_verify: require_review — follow-up skill "
                        "`autoreview` not loadable (fail-closed)"
                    )
                    state["_done_verify_last_reason"] = _ar_err
                    state["_require_review_incomplete"] = True
                    loop_state.context["_done_verify_last_reason"] = _ar_err
                    loop_state.context["_require_review_incomplete"] = True
                    return f"STAGE_ERROR: {_ar_err}"
        except Exception:
            logging.getLogger(__name__).debug("done_verify inject skipped", exc_info=True)
            from core.harness.execution.done_verify import done_verify_exception_is_hard

            _have_dv = loop_state.context.get("_done_verify")
            _inject_ctx = dict(loop_state.context)
            if bool(getattr(s, "uses_file_output", False) if s else False) or bool(
                state.get("uses_file_output")
            ):
                _inject_ctx.setdefault("_done_verify", {"require_completion_standard": True})
            if bool(getattr(s, "refactor_sop", False) if s else False) or bool(
                state.get("refactor_sop")
            ):
                _ov = dict(_inject_ctx.get("_done_verify") or {})
                _ov.setdefault("require_review", True)
                _inject_ctx["_done_verify"] = _ov
            if done_verify_exception_is_hard(_inject_ctx) and not (
                isinstance(_have_dv, dict) and _have_dv
            ):
                _inj_err = (
                    "done_verify: inject failed "
                    "(exception; fail-closed for coding/review)"
                )
                state["_done_verify_last_reason"] = _inj_err
                loop_state.context["_done_verify_last_reason"] = _inj_err
                return f"STAGE_ERROR: {_inj_err}"

        # Code meta-tool — stage / state overlay (Turing escape hatch)
        try:
            from core.harness.execution.meta_tool import apply_meta_tool_config

            _mt = getattr(s, "meta_tool", None) if s else None
            if not isinstance(_mt, dict) or not _mt:
                _mt = state.get("meta_tool") if isinstance(state.get("meta_tool"), dict) else {}
            apply_meta_tool_config(loop_state.context, _mt if isinstance(_mt, dict) else {})
        except Exception:
            logging.getLogger(__name__).debug("meta_tool inject skipped", exc_info=True)

        result = await loop.run(loop_state, LoopConfig(max_steps=max_steps))

        # Background review triggers (best-effort, never block the main flow)
        skill_nudge = int(_os.getenv("AIPLAT_SKILL_NUDGE_INTERVAL", "10"))
        memory_nudge = int(_os.getenv("AIPLAT_MEMORY_NUDGE_INTERVAL", "10"))
        if getattr(loop, '_iters_since_skill', 0) >= skill_nudge and skill_nudge > 0:
            try:
                from core.harness.memory.profile_builder import run_skill_review
                asyncio.create_task(run_skill_review(state))
            except Exception as e:
                logging.warning(str(e), exc_info=True)
        if getattr(loop, '_iters_since_memory', 0) >= memory_nudge and memory_nudge > 0:
            try:
                from core.harness.memory.profile_builder import extract_and_persist_profile
                asyncio.create_task(extract_and_persist_profile(state))
            except Exception as e:
                logging.warning(str(e), exc_info=True)

        # Phase 32: Dynamic orchestration — detect capability gaps and spawn sub-agents
        try:
            import os

            reasoning_raw = result.final_state.context.get("reasoning", "") or ""
            if reasoning_raw and len(reasoning_raw) > 50:
                from core.harness.coordination.dynamic_orchestrator import get_dynamic_orchestrator
                orch = get_dynamic_orchestrator()
                gap = await orch.sense_gap(reasoning_raw, str(s.agent_id or s.id) if s else "react")
                if gap:
                    _swarm_flag = os.getenv("AIPLAT_SWARM_MODE", "").strip().lower()
                    _src = str(s.agent_id or s.id) if s else "react"
                    if _swarm_flag in ("1", "true", "yes"):
                        # Opt-in Contract Net via SwarmBroker (await; not fire-and-forget)
                        await orch.execute_complex_task(
                            reasoning_raw[:2000],
                            state.get("session_id", ""),
                            source_agent_id=_src,
                            swarm_mode=True,
                        )
                    else:
                        asyncio.create_task(
                            orch.spawn(
                                gap["capability"],
                                f"Task context: {reasoning_raw[:500]}",
                                state.get("session_id", ""),
                                source_agent_id=_src,
                            )
                        )
        except Exception as e:
            logging.debug("dynamic_orchestrator skipped: %s", e)

        # Extract best output. Prefer delivered skill body / DONE output over the last
        # reasoner's short "DONE" envelope (skill_delivery=once often finishes that way).
        ctx = result.final_state.context
        # Surface HITL pause so run_workspace_agent does not greenwash as completed.
        try:
            from core.harness.interfaces.loop import LoopStateEnum as _LSE

            if getattr(result.final_state, "current", None) == _LSE.PAUSED:
                err = str(ctx.get("error") or "").strip().lower()
                if err in ("approval_required", "policy_denied"):
                    state["_agent_pause"] = err
                    if isinstance(ctx.get("approval"), dict):
                        state["_approval"] = ctx.get("approval")
                    if isinstance(ctx.get("policy"), dict):
                        state["_policy"] = ctx.get("policy")
        except Exception as e:
            logging.debug("stage_runner pause surface skipped: %s", e)
        # Oversight evidence page: surface done_verify counters onto pipeline state
        # (loop context alone is not persisted; evidence reads tool_result from state).
        try:
            for _k in (
                "_done_verify_veto_count",
                "_done_verify_exhausted",
                "_done_verify_last_reason",
                "_require_review_incomplete",
                "_coding_veto_last_reason",
                "_force_failed_status",
                "_finalize_hard_fail",
            ):
                if _k in ctx:
                    state[_k] = ctx[_k]
            _dv_cfg = ctx.get("_done_verify")
            if isinstance(_dv_cfg, dict):
                state["_done_verify"] = _dv_cfg
        except Exception as e:
            logging.debug("stage_runner done_verify surface skipped: %s", e)
        # Failures must win over skill body (otherwise timeout/ERROR greenwashes).
        _force = str(ctx.get("_force_failed_status") or "").strip().lower()
        _loop_failed = (not bool(getattr(result, "success", True))) or bool(
            ctx.get("_finalize_hard_fail")
        )
        if (
            ctx.get("_require_review_incomplete")
            or str(ctx.get("error") or "").startswith("done_verify:")
            or _force in ("timeout", "failed", "error", "cancelled", "canceled")
            or _loop_failed
        ):
            _rr_err = str(
                ctx.get("error")
                or ctx.get("_done_verify_last_reason")
                or getattr(result, "error", None)
                or (_force and f"forced_{_force}")
                or "require_review incomplete"
            ).strip()
            return f"STAGE_ERROR: {_rr_err}"
        try:
            from core.harness.execution.contrast_signals import copy_contrast_signals

            copy_contrast_signals(ctx, state)
        except Exception as e:
            logging.debug("stage_runner contrast surface skipped: %s", e)
        skill_body = str(ctx.get("_primary_skill_output") or "").split("[DELIVERY]", 1)[0].strip()
        if skill_body.startswith("[skill_delivery=once]"):
            parts = skill_body.split("\n\n", 1)
            skill_body = parts[1].strip() if len(parts) > 1 else skill_body
        done_out = str(ctx.get("output") or "").strip()
        reasoning_raw = str(ctx.get("reasoning") or "").strip()
        # Prefer substantial skill/DONE artifact over brief reasoning text
        used_skill_body = len(skill_body) >= 40
        candidates = [
            skill_body if used_skill_body else "",
            done_out if len(done_out) >= 40 else "",
            reasoning_raw,
            str(ctx.get("observation") or ""),
            str(ctx.get("action_result") or ""),
        ]
        reasoning = next((c for c in candidates if c and str(c).strip()), "") or done_out or reasoning_raw

        # ── Merge skill/tool outputs from observations ──
        # Skip when skill_delivery already promoted the skill body (avoid duplicating it).
        observations = ctx.get("_observations", [])
        if (not used_skill_body) and observations and isinstance(observations, list):
            # Collect non-trivial observations (skip filler like "No action to execute")
            meaningful = [
                str(o) for o in observations
                if isinstance(o, str) and len(o.strip()) > 20
                and "No action" not in str(o)
            ]
            if meaningful:
                delimiter = "\n\n---\n\n"
                all_obs = delimiter.join(meaningful)
                reasoning = f"{reasoning}{delimiter}[OBSERVATION]{delimiter}{all_obs}" if reasoning else all_obs

        step_count = int(getattr(result.final_state, "step_count", 0) or 0)
        tokens_used = int(getattr(result.final_state, "used_tokens", 0) or 0)
        if reasoning:
            state["step_count"] = step_count
        # 为什么：优先靠 LLM trace 挂 pipeline_state → rollup；此处仅当尚未入账时兜底，
        # 避免与 BudgetLedger 双计。
        _sk = ""
        _aliases: list = []
        try:
            stg = self.stage
            _sk = str(getattr(stg, "id", "") or "")
            for a in (
                getattr(stg, "output_artifact", None),
                getattr(stg, "skill_name", None),
                getattr(stg, "agent_id", None),
            ):
                t = str(a or "").strip()
                if t and t not in _aliases and t != _sk:
                    _aliases.append(t)
        except Exception:
            _sk = ""
        _bucket = state.get("stage_tokens") if isinstance(state.get("stage_tokens"), dict) else {}
        _already = False
        for _k in [_sk, *_aliases]:
            _e = _bucket.get(_k) if _k else None
            if isinstance(_e, dict) and int(_e.get("tokens") or 0) > 0:
                _already = True
                break
        if tokens_used and not _already:
            from core.harness.execution.pipeline_stage import record_stage_tokens

            # also_keys：工厂行可用 artifact/skill/agent_id 查到用量（不重复累加）
            record_stage_tokens(
                state, tokens_used, stage_key=_sk, also_keys=_aliases
            )
        elif _already and _sk:
            # rollup 常只写 progress.stage（artifact）；组内取 max 写回全部键，防 15.7k/8.4k 分叉
            try:
                _keys = [k for k in [_sk, *_aliases] if k]
                _best: dict = {}
                for _k in _keys:
                    _e = _bucket.get(_k)
                    if not isinstance(_e, dict):
                        continue
                    if int(_e.get("tokens") or 0) > int(_best.get("tokens") or 0):
                        _best = dict(_e)
                if _best:
                    for _k in _keys:
                        _bucket[_k] = dict(_best)
            except Exception:
                logging.getLogger(__name__).debug(
                    "stage_tokens alias mirror skipped", exc_info=True
                )
        if reasoning:
            return reasoning

        # Fallback: check if loop produced output in error case
        if result.output:
            return str(result.output)

        # FIX A: Surface loop errors instead of returning empty string
        if not result.success and result.error:
            return f"STAGE_ERROR: {result.error}"
        error_info = getattr(result, 'error', None)
        if error_info:
            return f"STAGE_ERROR: {error_info}"

        return ""
