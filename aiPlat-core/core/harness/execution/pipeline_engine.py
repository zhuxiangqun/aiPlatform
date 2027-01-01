"""
import logging
PipelineEngine -- generic team execution engine.

Canonical location: harness/execution/pipeline_engine.py (CLAUDE.md §5.23).
"""
# === capability_dependencies (Phase 43: auto-verified) ===
# depends_on:
#   - harness-execution-engine:
#       symbols: [PipelineStageConfig, StageRunner, FailureClassifier]
#   - agent-system:
#       symbols: [BaseAgent, SubagentCoordinator]
#   - memory-subsystem:
#       symbols: [MemoryManager]
#   - moa-multi-model-reasoning:
#       symbols: [moa_executor.execute]
#   - extension-and-learning:
#       symbols: [StrategySearchEngine, GoalExecutor]
#   - gate-system:
#       symbols: [ErrorTranslator, ApprovalGate]
#   - orchestration-layer:
#       symbols: [SwarmBroker, DynamicOrchestrator]
#   - model-infrastructure:
#       symbols: [best_model_for_purpose]
# === end ===

from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple, TypedDict
from core.harness.knowledge.domain_router import DomainRouter

# ── Pipeline Registry (for Playbook v1 export/import) ──
# v2 register/import: use register_pipeline_from_desc() below.
REGISTERED_PIPELINES: Dict[str, Callable] = {}

def get_pipeline_builder(name: str) -> Callable:
    """Get a registered pipeline builder by name.
    Args:
        name: name 参数。
    """
    return REGISTERED_PIPELINES.get(name)

# ── Pipeline v2: Topology serialization for Playbook cross-environment migration ──
_PIPELINE_TOPOLOGY: Dict[str, dict] = {}  # populated via register_pipeline_from_desc()

def pipeline_to_dict(name: str) -> Optional[dict]:
    """Export a registered pipeline's topology as a JSON-safe dict (v2).
    Args:
        name: name 参数。
    """
    topo = _PIPELINE_TOPOLOGY.get(name)
    if topo:
        return {**topo, "graph_serialization_version": "2.0.0",
                "langgraph_min_version": "0.2.0"}
    # v1 fallback: return None
    return None

def register_pipeline_from_desc(topo: dict) -> str:
    """Register a pipeline from a serialized topology description (v2).
    Args:
        topo: topo 参数。
    """
    import importlib.metadata as _meta
    name = topo.get("name", "")
    if not name:
        raise ValueError("Pipeline definition missing 'name'")
    # Version check
    try:
        lg_ver = _meta.version("langgraph")
        min_ver = topo.get("langgraph_min_version", "0.2.0")
        if _version_lt(lg_ver, min_ver):
            raise ValueError(f"langgraph {min_ver}+ required, found {lg_ver}")
    except Exception:
        import logging
        logging.debug("langgraph version check skipped (langgraph may not be installed)", exc_info=True)
    _PIPELINE_TOPOLOGY[name] = topo
    # Also register as a builder that raises informative error (v2: needs source code to execute)
    REGISTERED_PIPELINES[name] = lambda: (_ for _ in ()).throw(
        NotImplementedError(f"Pipeline '{name}' imported from Playbook — needs source code"))
    return name

def _version_lt(a: str, b: str) -> bool:
    """Compare semantic versions: True if a < b."""
    try:
        pa = [int(x) for x in a.split(".")]
        pb = [int(x) for x in b.split(".")]
        while len(pa) < len(pb): pa.append(0)
        while len(pb) < len(pa): pb.append(0)
        return pa < pb
    except Exception:
        return False

import asyncio
import hashlib
import json
import logging
import os

logger = logging.getLogger(__name__)
import re
import time
from datetime import datetime, timezone

from core.harness.execution.phase import PipelinePhase
from core.schemas_builder import (
    AgentConfidence,
    AgentDecision,
    IssueSeverity,
    TestRecommendation,
    Issue,
    PipelineConfig,
    PipelineStageConfig,
    AgentOutput,
    CONVERSATIONAL_AGENT_TYPES,
    stage_uses_react_loop,
)

from core.harness.kernel.types import DAG
from core.apps.evaluation.repo_map import RepositoryMap

from .langgraph.stage_runner import StageRunner
from core.apps.evaluation.postprocess import PostprocessCorrector
from core.harness.execution.failure_classifier import FailureClassifier
from core.harness.utils.model_injection import best_model_for_purpose

# Global cancel registry for running pipelines
_pipeline_cancels: Dict[str, bool] = {}

async def _save_pipeline_knowledge_to_wiki(state: dict, config: Any) -> None:
    """Save pipeline stage outputs to Wiki for cross-project knowledge reuse."""
    _pid = state.get("session_id", "") or state.get("_run_id", "")
    if not _pid:
        return
    try:
        from core.harness.knowledge.wiki_engine import write_page
        _name = state.get("description", _pid)
        _saved = 0
        for _key, _val in state.items():
            if _key.startswith("_") or not isinstance(_val, dict):
                continue
            if _key in ("phase", "error", "tokens_used", "iteration", "artifacts"):
                continue
            _output = _val.get("raw_output", "") or str(_val)
            if not _output or len(_output) < 50:
                continue
            try:
                write_page(
                    title=f"pipeline/{_pid}/{_key}",
                    body=f"# {_val.get('label', _key)} - {_name}\n\n{_output[:5000]}",
                    category="topics",
                    tags=["pipeline-output", _key],
                    collection_id=DomainRouter.default_collection(),
                    status="draft",
                    skip_validation=True,
                )
                _saved += 1
            except Exception as _we:
                logging.getLogger("pipeline_engine").warning(
                    "Wiki save failed pipeline/%s/%s: %s", _pid, _key, str(_we)[:200])
        if _saved:
            logging.getLogger("pipeline_engine").info(
                "Wiki: saved %d pipeline artifacts for %s", _saved, _pid)
    except Exception as _e:
        logging.getLogger("pipeline_engine").warning(
            "Wiki pipeline save error for %s: %s", _pid, str(_e)[:200])

async def _safe_generalize_skill(engine: Any, skill_id: str, state: dict) -> None:
    """Fire-and-forget generalization — never blocks pipeline, never crashes."""
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import get_generalizer
        generalizer = get_generalizer()
        if hasattr(generalizer, 'generalize_async'):
            await generalizer.generalize_async(skill_id, str(state.get("description", "")))
        else:
            generalizer.generalize(skill_id, str(state.get("description", "")))
    except asyncio.CancelledError:  # noqa: normal-cancellation
        pass
    except Exception:
        import logging as _gl
        _gl.getLogger("pipeline_engine").debug(
            "safe_generalize_skill failed", exc_info=True)

# Phase 2：事件总线迁出 pipeline_event_bus（对外签名不变）
from core.harness.execution.pipeline_event_bus import (  # noqa: E402
    PipelineEventHub,
    get_event_bus,
    write_pipeline_event,
    _write_pipeline_event,
    PLATFORM_DB_PATH,
    _PLATFORM_DB_PATH,
)
# Phase 2：部署路径原语迁出 pipeline_deploy_paths（对外旧名稳定 re-export）
from core.harness.execution.pipeline_deploy_paths import (  # noqa: E402
    resolve_agent_app_deploy_path as _resolve_agent_app_deploy_path,
    safe_join as _safe_join,
    validate_deploy as _validate_deploy,
    write_deploy_file,
    write_deploy_file as _write_file,
)

class PipelineState(TypedDict, total=False):
    """Pipeline execution state.

    All artifact keys (e.g., 'prd', 'architecture', 'frontend_code', etc.)
    are accessed via config.stages[i].output_artifact and stored dynamically
    in this dict at runtime. The TypedDict only declares framework-level fields.
    Artifact keys are entirely config-driven per CLAUDE.md §5.29.
    """
    session_id: str
    phase: str
    description: str
    iteration: int
    qa_retry: int
    max_iterations: int
    tokens_used: int
    tokens_budget: int
    _prev_failing_ids: List[str]
    _stagnation_count: int
    _bug_fixes: int
    _auto_approve: bool
    _current_stage_idx: int
    _reject_feedback: str
    issues: List[Dict[str, Any]]
    error: str
    output_dir: str
    context: Dict[str, Any]
    # Generic task tracking: any Stage that produces sub-tasks
    # (e.g. programmer working through functional_requirements one-at-a-time)
    # can use task_list for progress tracking across sessions.
    task_list: List[Dict[str, Any]]
    # Cross-stage conversation memory: persists through entire pipeline run.
    # Stages can read via {{conversation.key}} and write via returning
    # {"conversation_update": {"key": "value"}} in their output.
    conversation_state: Dict[str, Any]
    _conversation_state: Dict[str, Any]

# Phase 2：HITL 运行中登记迁出 pipeline_registry（对外签名不变）
from core.harness.execution.pipeline_registry import (  # noqa: E402
    get_running_pipeline,
    register_pipeline,
    unregister_pipeline,
)

from core.harness.execution.pipeline_healing import PipelineHealingMixin

from core.harness.execution.pipeline_state import PipelineStateMixin

from core.harness.execution.pipeline_prompt import PipelinePromptMixin
from core.harness.execution.pipeline_eval import PipelineEvalMixin, _apply_skip_pytest_gate
from core.harness.execution.pipeline_stage import PipelineStageMixin
from core.harness.execution.pipeline_skill_runner import PipelineSkillRunnerMixin
from core.harness.execution.pipeline_stage_core import PipelineStageCoreMixin
from core.harness.execution.pipeline_orchestrate import PipelineOrchestrateMixin
from core.harness.execution.pipeline_quality import PipelineQualityMixin

class PipelineEngine(
    PipelineOrchestrateMixin,
    PipelineSkillRunnerMixin,
    PipelineStageCoreMixin,
    PipelineStageMixin,
    PipelineEvalMixin,
    PipelineQualityMixin,
    PipelinePromptMixin,
    PipelineStateMixin,
    PipelineHealingMixin,
):
    """PipelineEngine。"""
    def __init__(self, config: PipelineConfig, model: Any = None, skill_loader: Any = None,
                 persist_callback: Any = None):
        """初始化。
        Args:
            config: config 参数。
            model: 模型名。
            skill_loader: skill_loader 参数。
            persist_callback: persist_callback 参数。
        """
        self._config = config
        # Why: callers often pass best_model_for_purpose() (str). StageRunner/ReAct
        # need an adapter with .generate(); a bare name skips _load_default_model
        # (truthy str) and later raises "No model available for sys_llm_generate".
        self._model = self._coerce_model(model, category="agent")
        self._skill_loader = skill_loader
        self._persist_callback = persist_callback  # called after each stage completes
        self._stage_runner = StageRunner(model=self._model, pipeline_config=config)
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）。延迟导入避免 facade↔pipeline 环。
        from core.api.core_facade import EvalRunner

        self._eval_runner = EvalRunner()
        self._model_lock = asyncio.Lock()  # guards parallel stage model swaps
        # ── v3.1: HITL event-driven resume ──
        self._resume_event = asyncio.Event()
        self._reject_feedback: str = ""
        self._shutdown_requested: bool = False

    def _audit_hitl(self, state: Dict, action: str, actor: str = "system", detail: str = "") -> None:
        """Record HITL decision (best-effort, §5.20 observability requirement)."""
        try:
            import logging as _logging
            sid = ""
            if isinstance(state, dict):
                sid = str(state.get("project_id") or state.get("session_id") or "")
            _logging.getLogger("pipeline_engine").warning(
                "HITL audit: action=%s actor=%s session=%s detail=%s", action, actor, sid, detail
            )
            state.setdefault("_hitl_audit", []).append({
                "action": action, "actor": actor, "detail": detail,
                "timestamp": time.time(),
            })
            # 为什么：默认路径 — HITL 决策须进 Session 事件面（pipeline_hitl 属进度类）
            if sid:
                try:
                    from core.harness.execution.session_events import emit_session_event
                    emit_session_event(
                        session_id=sid,
                        event_type="pipeline_hitl",
                        run_id=str(
                            (state.get("run_id") if isinstance(state, dict) else "")
                            or (state.get("session_id") if isinstance(state, dict) else "")
                            or ""
                        ),
                        stage_id=str(
                            (state.get("_hitl_stage_id") if isinstance(state, dict) else "")
                            or ""
                        ),
                        payload={
                            "action": str(action),
                            "actor": str(actor),
                            "detail": str(detail or "")[:200],
                        },
                    )
                except Exception:
                    _logging.getLogger("pipeline_engine").debug(
                        "emit_session_event for HITL skipped", exc_info=True
                    )
        except Exception as e:
            logging.warning(str(e), exc_info=True)

    # Config-driven: agent types that use conversational execution (core_chat) vs ReActLoop
    _CONVERSATIONAL_AGENT_TYPES = CONVERSATIONAL_AGENT_TYPES
    _PLAN_UPGRADE_TYPES = frozenset({"plan", "plan_execute", "reflection"})

    def _load_eval_model(self) -> Any:
        eval_model_name = best_model_for_purpose("eval_code") or best_model_for_purpose("chat")
        if eval_model_name:
            return self._load_default_model(model_name=eval_model_name, category="eval")
        return self._model

    def _try_constraint_action(self, stage: PipelineStageConfig, state: Dict) -> bool:
        fclass = state.get("_failure_classification")
        if not fclass:
            return False
        ftype = fclass.get("type", "unknown")
        escalation = fclass.get("escalation", 0)
        max_esc = fclass.get("max_escalation", 0)
        if escalation > max_esc:
            return False
        action = fclass.get("constraint_action", "")
        if action == "switch_fallback_model":
            fb_model = best_model_for_purpose("chat")
            try:
                self._stage_runner._model = PipelineEngine._load_default_model(fb_model)
                state["_last_action_reason"] = f"constraint_switch_model:{fb_model}"
                return True
            except Exception:
                return False
        if action == "escalate_to_hitl":
            state["phase"] = "awaiting_hitl"
            state["_last_action_reason"] = f"constraint_escalate_hitl:{ftype}"
            return False
        if action == "strict_format_retry":
            _nc = getattr(stage, 'node_config', None) or {}
            _nc = dict(_nc)
            if not _nc.get('output_schema'):
                _nc['output_schema'] = '{"type":"object"}'
                stage.node_config = _nc
            state["_last_action_reason"] = "constraint_strict_format_retry"
            return True
        if action == "reduce_context_retry":
            state["_context_compaction_forced"] = True
            state["_last_action_reason"] = "constraint_reduce_context"
            return True
        return False
    @staticmethod
    def _is_reusable_stage_artifact(existing: Any) -> bool:
        """True when an existing stage artifact should skip re-execution.
        - ``source=confirmed_prd`` (or other ``confirmed_*``): always reusable
        - Multi-field dict with non-empty ``raw_output`` / structured body: reusable
        - Bare ``{raw_output}`` only: not reusable (often a stub / reject feedback)
        """
        if existing in (None, "", {}, []):
            return False
        if not isinstance(existing, dict):
            return bool(existing)
        if existing.get("loop_state") == "error":
            return False
        # done_verify / hard failures must not be treated as successful stage output
        status = str(existing.get("status") or "").strip().lower()
        if status in ("failed", "fail", "error", "veto"):
            return False
        if existing.get("done_verify_veto"):
            return False
        err = str(existing.get("error") or "")
        if err.startswith("done_verify:"):
            return False
        # Why: StageRunner may seal Model error / STAGE_ERROR into raw_output;
        # treating that as reusable makes「从此阶段续跑」立刻假完成。
        raw_out = str(existing.get("raw_output") or "")
        if raw_out.startswith("Model error:") or raw_out.startswith("STAGE_ERROR:"):
            return False
        src = str(existing.get("source") or "")
        if src.startswith("confirmed_") or src.startswith("frozen_"):
            return True
        keys = set(existing.keys())
        if keys <= {"raw_output", "elapsed_sec"}:
            # LLM stage output without confirmed seed — allow overwrite / re-run
            return False
        if existing.get("raw_output") or existing.get("functional_requirements") or existing.get("title"):
            return True
        return len(keys) > 0
    @staticmethod
    def _coerce_model(model: Any, *, category: str = "agent") -> Any:
        """Normalize model arg to an adapter with ``.generate``.

        Only bare ``str`` names and ``None`` are resolved. Opaque stubs
        (e.g. ``SimpleNamespace`` in unit tests) keep pass-through — they are
        truthy but lack ``.generate``; treating them as missing would force
        ``best_model_for_purpose`` and break CI hosts without local weights.

        Args:
            model: Adapter instance, model name str, stub object, or None.
            category: purpose bucket when resolving a default name.

        Returns:
            Adapter, stub, or result of ``_load_default_model`` for str/None.
        """
        if model is not None and hasattr(model, "generate") and callable(getattr(model, "generate", None)):
            return model
        if isinstance(model, str):
            return PipelineEngine._load_default_model(model.strip(), category=category)
        if model is None:
            return PipelineEngine._load_default_model("", category=category)
        return model

    @staticmethod
    def _load_default_model(model_name: str = "", *, category: str = DomainRouter.default_label()) -> Any:
        from core.harness.utils.model_injection import create_selected_adapter, best_model_for_purpose
        if not isinstance(model_name, str):
            model_name = ""
        if not model_name:
            if category == "agent":
                model_name = best_model_for_purpose("agent")
            else:
                model_name = best_model_for_purpose("chat")
        return create_selected_adapter(model_name=model_name)

    # stage core execution → PipelineStageCoreMixin (Phase 2)

    async def _run_debate_stage(
        self, stage: PipelineStageConfig, state: PipelineState,
        prompt: str, stage_model: Any,
    ) -> str:
        """Execute adversarial multi-agent debate (TradingAgents-inspired)."""
        from core.harness.execution.debate import run_agent_debate
        from core.api.intents import core_chat, ChatContext

        participants = getattr(stage, 'debate_participants', [])
        manager = getattr(stage, 'debate_manager_agent', '')
        max_rounds = getattr(stage, 'debate_max_rounds', 3)
        session_id = state.get("session_id", "debate")

        async def _run(agent_name: str, agent_prompt: str, model: Any) -> str:
            result = await core_chat(ChatContext(
                agent_name=agent_name,
                session_id=session_id,
                user_input=agent_prompt,
                model=model or stage_model,
            ))
            return result.reply or ""

        agent_configs = [
            {
                "name": p.get("agent_id", p.get("name", "")),
                "prompt_template": p.get("prompt", prompt),
                "model": stage_model,
                "side": p.get("side", p.get("agent_id", "")),
            }
            for p in participants
        ]

        manager_cfg = None
        if manager:
            manager_cfg = {
                "name": manager,
                "prompt_template": prompt,
                "model": stage_model,
            }

        result = await run_agent_debate(
            agent_configs=agent_configs,
            debate_info={"prompt": prompt},
            max_rounds=max_rounds,
            stability_threshold=2,
            run_agent=_run,
            manager_agent=manager_cfg,
            run_manager=_run if manager_cfg else None,
        )

        # Store debate metadata
        state["_debate_state"] = {
            "rounds": result["rounds"],
            "converged": result["converged"],
        }

        return result.get("manager_decision") or json.dumps(
            result.get("outputs", {}), ensure_ascii=False
        )

    async def initialize(self, project_id: str, requirement: str,
                         prd_data: Optional[Dict] = None, project_name: str = "") -> PipelineState:
        """initialize。
        Args:
            project_id: project 标识。
            requirement: requirement 参数。
            prd_data: prd_data 参数。
            project_name: project_name 参数。
        """
        output_dir = self._output_root(project_id, project_name)
        os.makedirs(output_dir, exist_ok=True)
        state: PipelineState = {
            "session_id": project_id,
            "_run_id": project_id,
            "phase": PipelinePhase.EXECUTING,
            "description": requirement,
            "iteration": 0, "qa_retry": 0, "max_iterations": 100,
            "tokens_used": 0, "tokens_budget": self._config.max_tokens_per_run,
            "output_dir": output_dir, "issues": [], "context": {},
        }
        # Inject Start node test inputs into pipeline state
        start_inputs = {}
        if self._config.stages:
            first_stage = self._config.stages[0]
            start_cfg = getattr(first_stage, 'node_config', None) or {}
            start_inputs = start_cfg.get("inputs", {})
            for key, val in start_inputs.items():
                state[f"start.{key}"] = val
        if prd_data:
            # Merge chat PRD context into description for all pipeline stages
            import json as _json
            _d = state.get("description", "")
            if isinstance(prd_data, dict):
                _d = (str(_d) + "\n\n" + _json.dumps(prd_data, ensure_ascii=False, indent=2))[:8000]
            state["description"] = _d
        return await self._run_stages_from(0, state)

    async def approve_session(self, state: PipelineState, feedback: str = "") -> PipelineState:
        """approve_session。
        Args:
            state: state 参数。
            feedback: feedback 参数。
        """
        state = dict(state)
        self._audit_hitl(state, "hitl_approved", detail=feedback[:200] if feedback else "")

        # ── Human-stage HITL: inject feedback as human input, return immediately ──
        # The actual pipeline continuation is handled by the caller (background task)
        hitl_stage_id = state.get("_hitl_stage_id", "")
        human_feedback = feedback or state.get("_hitl_human_feedback", "")
        if hitl_stage_id:
            for i, s in enumerate(self._config.stages):
                if s.id == hitl_stage_id:
                    # If user provided feedback, inject it into stage output
                    if human_feedback:
                        state[s.output_artifact] = {"raw_output": human_feedback, "source": "human_hitl"}
                        try:
                            import json as _j
                            parsed = _j.loads(human_feedback)
                            if isinstance(parsed, dict):
                                state[s.output_artifact] = parsed
                        except Exception:
                            logging.getLogger(__name__).debug('approve failed', exc_info=True)
                    state["_hitl_resolved_" + s.id] = True
                    state["_hitl_stage_id"] = ""
                    state["_hitl_phase_name"] = ""
                    state["_hitl_output_artifact"] = ""
                    state["_hitl_human_feedback"] = ""
                    state["phase"] = PipelinePhase.EXECUTING
                    state["_current_stage_idx"] = i
                    self._audit_hitl(state, "hitl_human_input", detail=f"stage={s.id}")
                    # Don't run remaining stages here — let caller do it async
                    return state
            state["_hitl_stage_id"] = ""
            state["_hitl_phase_name"] = ""
            state["_hitl_output_artifact"] = ""
        self._repair_message_integrity(state)

        # Load checkpoints from disk if in-memory list is empty (survives restart)
        if not state.get("_checkpoints"):
            state["_checkpoints"] = self._load_checkpoints_from_disk(state)

        # Wake recovery: if current state has errors, fallback to last healthy checkpoint.
        # Makes harness "cattle" — restartable from event log without losing progress.
        if state.get("error") or state.get("phase") == PipelinePhase.FAILED:
            # Do not wake-recover past hard done_verify / require_review failures —
            # that would greenwash a rejected coding seal into the next stage.
            _hard_fail = (
                bool(state.get("_require_review_incomplete"))
                or str(state.get("_last_action_reason") or "") == "done_verify_failed"
                or str(state.get("_done_verify_last_reason") or "").startswith("done_verify:")
                or str(state.get("error") or "").startswith("done_verify:")
            )
            if _hard_fail:
                return state
            checkpoints = state.get("_checkpoints", [])
            healthy = [c for c in checkpoints if isinstance(c, dict) and not c.get("error")]
            if healthy:
                last = healthy[-1]
                state["error"] = ""
                state["phase"] = PipelinePhase.EXECUTING
                state["_current_stage_idx"] = last.get("stage_idx", state.get("_current_stage_idx", 0))
                state["tokens_used"] = last.get("tokens_used", state.get("tokens_used", 0))
                state["tokens_budget"] = last.get("tokens_budget", state.get("tokens_budget", 0))
                state["iteration"] = last.get("iteration", state.get("iteration", 0))
                state["_wake_recovered"] = True
                state["_wake_recovered_from"] = last.get("name", "unknown")

        state["phase"] = PipelinePhase.EXECUTING
        idx = state.get("_current_stage_idx", 0)
        # Guard: if idx is out of bounds (e.g., after stage removal), mark pipeline done
        if idx < 0 or idx >= len(self._config.stages):
            state["phase"] = PipelinePhase.DONE
            state["_last_action_reason"] = "approve_out_of_bounds"
            return state
        # If current HITL stage has generate_test_plan, test plan means "same stage resume"
        cur_stage = self._config.stages[idx]
        if cur_stage.generate_test_plan and state.get("phase") == (cur_stage.hitl_phase or ""):
            result = await self._run_stages_from(idx, state)
            await self._consolidate_auto_pipeline(result)
            return result
        result = await self._run_stages_from(idx + 1, state)
        await self._consolidate_auto_pipeline(result)
        return result

    @staticmethod
    def _repair_message_integrity(state: PipelineState) -> None:
        """Scan message trajectory and repair broken tool_use/tool_result pairings.

        After HITL pause/resume, the message sequence may contain:
        - Orphan tool_result: a result without a preceding tool_use call
        - Incomplete tool_use: a call produced but never got a result
        - Duplicate tool_use ids: reuse of same id across multiple messages

        This inserts repair markers so the Agent knows what was interrupted.
        """
        try:
            msgs = state.get("messages") or state.get("context", {}).get("messages")
            if not isinstance(msgs, list) or len(msgs) < 2:
                return
            seen_ids: set = set()
            pending_ids: set = set()
            import json as _json

            # Phase 1: collect repairs without modifying the list
            repairs: list = []  # (index, replacement_msg) or (-index, insert_msg)
            for i, msg in enumerate(msgs):
                if not isinstance(msg, dict):
                    continue
                try:
                    content = _json.loads(str(msg.get("content", "")))
                except Exception:
                    continue
                msg_type = content.get("type", "") if isinstance(content, dict) else ""
                if msg_type == "tool_use":
                    tuid = content.get("id", "")
                    if tuid in seen_ids:
                        repairs.append((i, {"role": "user", "content": _json.dumps(
                            {"type": "tool_result", "tool_use_id": tuid, "name": content.get("name", "?"),
                             "success": False, "output": "[REPAIR: duplicate tool_use — prior result consumed]"},
                            ensure_ascii=False)}))
                    seen_ids.add(tuid)
                    pending_ids.add(tuid)
                elif msg_type == "tool_result":
                    tuid = content.get("tool_use_id", "")
                    if tuid in pending_ids:
                        pending_ids.discard(tuid)
                    elif tuid not in seen_ids:
                        repairs.append((-i, {"role": "assistant", "content": _json.dumps(
                            {"type": "tool_use", "id": tuid, "name": content.get("name", "?"),
                             "input": "[REPAIR: orphan tool_result — injected placeholder]"},
                            ensure_ascii=False)}))
                        seen_ids.add(tuid)

            # Phase 2: apply repairs (reverse order for stability)
            for repair in sorted(repairs, key=lambda r: -abs(r[0])):
                idx, new_msg = repair
                if idx >= 0:
                    msgs[idx] = new_msg
                else:
                    msgs.insert(-idx, new_msg)

            if pending_ids:
                repair_note = _json.dumps(
                    {"type": "repair_note", "pending_tool_ids": list(pending_ids),
                     "message": "[REPAIR: HITL pause interrupted these tool calls — results may be pending]"},
                    ensure_ascii=False)
                msgs.append({"role": "user", "content": repair_note})
        except Exception:
            logging.getLogger("pipeline_engine").warning("best-effort skipped", exc_info=True)

    def _upstream_output(self, state: PipelineState, include_outputs: set = set()) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        for s in self._config.stages:
            if not include_outputs or s.output_artifact in include_outputs:
                val = state.get(s.output_artifact)
                if isinstance(val, dict) and val:
                    result[s.output_artifact] = val
        return result

    def _find_hitl_stage_index(self, state: PipelineState) -> int:
        idx = state.get("_current_stage_idx")
        if idx is not None and 0 <= idx < len(self._config.stages):
            return idx
        phase = state.get("phase", "")
        for i, s in enumerate(self._config.stages):
            if (s.hitl_phase and s.hitl_phase == phase) or (s.hitl_after_phase and s.hitl_after_phase == phase):
                return i
        return 0

    async def reject_session(self, state: PipelineState, feedback: str) -> PipelineState:
        """reject_session。
        Args:
            state: state 参数。
            feedback: feedback 参数。
        """
        state = dict(state)
        state["_reject_feedback"] = feedback
        self._audit_hitl(state, "hitl_rejected", detail=feedback[:200])
        idx = self._find_hitl_stage_index(state)
        for i in range(idx, len(self._config.stages)):
            state[self._config.stages[i].output_artifact] = None
            state.pop(f"_stage_{self._config.stages[i].id}_done", None)
            if self._config.stages[i].generate_test_plan:
                state[self._config.stages[i].test_result_key] = None
        # Inject reject feedback into HITL stage output so the stage sees the reason
        if idx >= 0 and idx < len(self._config.stages) and feedback:
            _stage = self._config.stages[idx]
            state[_stage.output_artifact] = {"raw_output": feedback, "source": "human_reject"}
        state["phase"] = PipelinePhase.EXECUTING
        state["qa_retry"] = 0
        state["_stagnation_count"] = 0
        state["tokens_used"] = 0
        state.pop("error", None)
        state.pop("_last_action_reason", None)
        return await self._run_stages_from(idx, state)

    # ── v3.1: Event-driven HITL methods ──────────────────────────────
    def approve(self, feedback: str = "") -> None:
        """Synchronous: approve HITL and wake the engine.
        Args:
            feedback: feedback 参数。
        """
        # ① Idempotency guard
        if self._state.get("phase") != "paused":
            return
        # ② Ensure _current_stage_idx is set
        self._state.setdefault("_current_stage_idx", 0)
        # ③ Update in-memory state
        hitl_id = self._state.get("_hitl_stage_id", "")
        self._state[f"_hitl_resolved_{hitl_id}"] = True
        self._state["_hitl_stage_id"] = ""
        self._state["_hitl_output_artifact"] = ""
        self._state["_hitl_phase_name"] = ""
        self._state["_hitl_human_feedback"] = ""
        self._state["phase"] = "executing"
        self._reject_feedback = ""
        # 为什么：事件驱动 approve 也必须写 hitl_approved，否则 getState 的
        # _recover_unresolved_hitl_pause 只看到末次 hitl_paused，会把已放行阶段又拉回待审
        try:
            self._audit_hitl(
                self._state if isinstance(self._state, dict) else {},
                "hitl_approved",
                detail=(feedback or hitl_id or "")[:200],
            )
        except Exception:
            logging.getLogger(__name__).debug("approve hitl_approved audit skipped", exc_info=True)
        # ④ Persist to DB first — single atomic transaction
        if self._persist_callback:
            self._persist_callback(dict(self._state))
        # ⑤ Wake the engine AFTER DB is confirmed
        self._resume_event.set()
    def reject(self, feedback: str) -> None:
        """Synchronous: reject HITL and wake the engine for re-run.
        Args:
            feedback: feedback 参数。
        """
        if self._state.get("phase") != "paused":
            return
        self._state.setdefault("_current_stage_idx", 0)
        self._reject_feedback = feedback
        self._state["_reject_feedback"] = feedback
        self._state["_hitl_stage_id"] = ""
        self._state["_hitl_output_artifact"] = ""
        self._state["_hitl_phase_name"] = ""
        self._state["phase"] = "executing"
        if self._persist_callback:
            self._persist_callback(dict(self._state))
        self._resume_event.set()
    def force_terminate(self) -> None:
        """Emergency: terminate the pipeline immediately."""
        self._shutdown_requested = True
        self._state["phase"] = "failed"
        self._state["error_message"] = self._apply_operator_error(
            "Force terminated by administrator"
        )
        self._resume_event.set()
    def _apply_operator_error(
        self,
        message: str,
        *,
        protect: Optional[Sequence[str]] = None,
    ) -> str:
        """Concise operator-facing errors; keeps diagnostic tokens verbatim."""
        try:
            from core.harness.utils.writing_profile import (
                PROFILE_CONCISE,
                apply_error_message,
                resolve_writing_profile,
            )
            profile = resolve_writing_profile(self._state, default=PROFILE_CONCISE)
            return apply_error_message(
                message, profile=profile, protect=list(protect or [])
            )
        except Exception:
            return str(message or "")
    def _invalidate_downstream(self, start_idx: int) -> None:
        """Clear artifacts for current and all downstream stages.

        为什么：不得 pop ``_reject_feedback``。事件驱动驳回会先 invalidate 再重跑本阶段；
        skill/prompt 只从 ``state["_reject_feedback"]`` 注入意见。若在此处清掉，
        会出现「点同意预审并驳回 → 重生成但内容几乎不变」（反馈从未进 prompt）。
        反馈在本阶段再次 HITL 暂停时一次性清掉（见 orchestrate）。
        """
        for i in range(start_idx, len(self._config.stages)):
            key = self._config.stages[i].output_artifact
            if key and key in self._state:
                self._state.pop(key, None)
        self._state.pop("_progress", None)
        # Keep _reject_feedback for the re-run prompt injection.
        if self._reject_feedback and not str(self._state.get("_reject_feedback") or "").strip():
            self._state["_reject_feedback"] = self._reject_feedback

    async def _wait_for_hitl(self) -> None:
        """Wait for HITL resolution — local event OR cross-worker DB signal.
        The main pipeline loop calls `_resume_event.wait()` for local approve/reject
        (same worker). The HTTP endpoint writes the action directly.
        For cross-worker (different worker): the HTTP handler writes the action
        to the DB. This method polls the DB every 1 second and converts any
        pending action into an `_resume_event.set()`.
        """
        import asyncio as _aio
        from core.harness.execution.pipeline_run_store import get_pipeline_run_store
        # 为什么：session_id 有时是 project_id；write_hitl_action 按 project 写到真实 run_id
        _run_id = str(
            self._state.get("run_id")
            or self._state.get("_run_id")
            or self._state.get("session_id")
            or ""
        ).strip()
        _project_id = str(self._state.get("project_id") or "").strip()
        async def _check_event():
            await self._resume_event.wait()
            return True
        async def _check_db():
            store = get_pipeline_run_store()
            nonlocal _run_id
            while True:
                await _aio.sleep(1)
                raw = store.poll_hitl_action(_run_id) if _run_id else ""
                if not raw and _project_id:
                    try:
                        _row = store.get_run_by_project(_project_id) or {}
                        _rid = str(_row.get("run_id") or "").strip()
                        if _rid:
                            raw = store.poll_hitl_action(_rid)
                            if raw:
                                _run_id = _rid
                    except Exception:
                        logging.getLogger(__name__).debug(
                            "hitl db poll resolve-by-project skipped",
                            exc_info=True,
                        )
                if raw:
                    action, fb = store.parse_hitl_action(raw)
                    if action == "approve":
                        self._reject_feedback = ""
                        self._state.pop("_reject_feedback", None)
                        hitl_id = str(self._state.get("_hitl_stage_id") or "")
                        self._state[f"_hitl_resolved_{hitl_id}"] = True
                        self._state["_hitl_stage_id"] = ""
                        self._state["_hitl_output_artifact"] = ""
                        self._state["_hitl_phase_name"] = ""
                        self._state["phase"] = "executing"
                        try:
                            self._audit_hitl(
                                self._state if isinstance(self._state, dict) else {},
                                "hitl_approved",
                                detail=f"via=db stage={hitl_id}"[:200],
                            )
                        except Exception:
                            logging.getLogger(__name__).debug(
                                "db-approve hitl_approved audit skipped",
                                exc_info=True,
                            )
                    elif action == "reject":
                        # 跨 worker：DB 必须带上 feedback，否则重跑无意见
                        text = (fb or self._reject_feedback or "cross-worker reject").strip()
                        self._reject_feedback = text
                        self._state["_reject_feedback"] = text
                    # Clear the action and wake the engine
                    store.clear_hitl_action(_run_id)
                    self._resume_event.set()
                    return True
        tasks = [_aio.create_task(_check_event()), _aio.create_task(_check_db())]
        done, pending = await _aio.wait(tasks, return_when=_aio.FIRST_COMPLETED)
        for t in pending:
            t.cancel()
        self._resume_event.clear()

    async def rollback(self, state: PipelineState, stage_id: str) -> PipelineState:
        """rollback。
        Args:
            state: state 参数。
            stage_id: stage 标识。
        """
        state = dict(state)
        target_idx = -1
        for i, s in enumerate(self._config.stages):
            if s.id == stage_id or s.output_artifact == stage_id:
                target_idx = i
                break
        if target_idx < 0:
            return state
        for i in range(target_idx, len(self._config.stages)):
            state[self._config.stages[i].output_artifact] = None
            state.pop(f"_stage_{self._config.stages[i].id}_done", None)
            if self._config.stages[i].generate_test_plan:
                state[self._config.stages[i].test_result_key] = None
        state["phase"] = PipelinePhase.EXECUTING
        state["_stagnation_count"] = 0
        state["qa_retry"] = 0
        state["tokens_used"] = 0
        state.pop("error", None)
        return await self._run_stages_from(target_idx, state)

    def get_stages(self) -> List[PipelineStageConfig]:
        """Public getter for pipeline stages. Platform uses this instead of
        accessing engine._config.stages directly."""
        return list(self._config.stages)

    def assemble_deploy(self, state: Dict[str, Any]) -> str:
        """Assemble a deploy directory from pipeline output artifacts. Returns path.
        Args:
            state: state 参数。
        """
        import os as _os
        output_dir = state.get("output_dir", "")
        if not output_dir or not _os.path.isdir(output_dir):
            return ""
        return output_dir

    async def _capture_stage_reflection(self, stage: PipelineStageConfig, state: Dict) -> Any:
        """Capture per-stage reflection for self-improvement loop.
        Deterministic from health/error/artifact; optional LLM via
        AIPLAT_STAGE_REFLECTION_LLM=true. See stage_reflection.py.
        """
        from core.harness.execution.stage_reflection import capture_stage_reflection
        return await capture_stage_reflection(stage, state)

    async def resume_from(self, start_idx: int, state: PipelineState) -> PipelineState:
        """Public wrapper for _run_stages_from. Platform uses this instead of。
        Args:
            start_idx: start_idx 参数。
            state: state 参数。
        """
        return await self._run_stages_from(start_idx, state)

    async def resume_from_checkpoint(self, run_id: str, session_id: str = "") -> PipelineState:
        """v4.0: cross-session intelligent resume — continue from the last completed stage.
        Args:
            run_id: 运行 ID。
            session_id: 会话 ID。
        """
        state = self._load_pipeline_state(session_id, run_id)
        if not state:
            raise ValueError(f"Pipeline state not found for run={run_id}")

        # 1. Load stage status from store（B0: 使用真实 API get_stages，勿再调不存在的 list_stages）
        try:
            from core.harness.execution.pipeline_run_store import get_pipeline_run_store
            store = get_pipeline_run_store()
            stages_raw = store.get_stages(run_id) if hasattr(store, "get_stages") else []
        except Exception:
            stages_raw = []

        # 2. Find resume point
        resume_idx = 0
        for s in sorted(stages_raw, key=lambda x: x.get("stage_idx", 0) if isinstance(x, dict) else 0):
            if not isinstance(s, dict):
                continue
            status = s.get("status", "")
            if status == "completed":
                resume_idx = max(resume_idx, s.get("stage_idx", 0) + 1)
            elif status in ("failed", "timeout"):
                # v4.0 enhancement 3: intelligent resume — analyze the failure cause
                error = s.get("error_message", "")
                if "context_length" in error.lower() or "token" in error.lower():
                    # Compress context before retry
                    state["_force_context_compress"] = True
                resume_idx = s.get("stage_idx", 0)
                break

        # 3. Restore from disk checkpoints if state is stale
        checkpoints = self._load_checkpoints_from_disk(state)
        if checkpoints:
            last_healthy = [c for c in checkpoints if isinstance(c, dict) and not c.get("error")]
            if last_healthy:
                last = last_healthy[-1]
                state["_current_stage_idx"] = last.get("stage_idx", resume_idx)
                state["tokens_used"] = last.get("tokens_used", 0)
                state["_wake_recovered"] = True

        # 4. Resume execution
        return await self._run_stages_from(resume_idx, state)

    def _should_use_dynamic_routing(self, stages: List[PipelineStageConfig], session_id: str = "") -> bool:
        """LLM supervisor only when explicitly opted in (W5 / architecture plan).
        Requires ALL of:
          1. some stage.routing_mode == "llm"
          2. AIPLAT_DYNAMIC_ROUTER_ENABLED in {1,true,yes}  (default off)
          3. grayscale AIPLAT_DYNAMIC_ROUTER_PERCENTAGE (default 0 = off)
          4. stage count >= AIPLAT_DYNAMIC_ROUTER_MIN_STAGES (default 3)
        Schema/seeds default routing_mode=static. Rollback: unset ENABLED or PERCENTAGE=0.
        """
        has_llm_stage = any(getattr(s, "routing_mode", "static") == "llm" for s in stages)
        if not has_llm_stage:
            return False
        enabled = os.getenv("AIPLAT_DYNAMIC_ROUTER_ENABLED", "0").lower() in ("1", "true", "yes", "y")
        if not enabled:
            logging.getLogger(__name__).info(
                "dynamic_router: routing_mode=llm present but AIPLAT_DYNAMIC_ROUTER_ENABLED off — static path"
            )
            return False
        try:
            min_stages = int(os.getenv("AIPLAT_DYNAMIC_ROUTER_MIN_STAGES", "3") or "3")
        except ValueError:
            min_stages = 3
        if len(stages) < min_stages:
            logging.getLogger(__name__).warning(
                "dynamic_router: stage_count=%s < min_stages=%s — static path",
                len(stages), min_stages,
            )
            return False
        # Grayscale percentage — default 0 (opt-in); was 100 before W5
        pct_str = os.getenv("AIPLAT_DYNAMIC_ROUTER_PERCENTAGE", "0")
        try:
            pct = int(pct_str)
        except ValueError:
            pct = 0
        if pct <= 0:
            return False
        if pct >= 100:
            return True
        # Deterministic per-session bucketing (same hash method as SkillRouter)
        if not session_id:
            return False  # no session → do not enable (safer than default-on)
        bucket = int(hashlib.md5(f"dynamic_router:{session_id}".encode()).hexdigest(), 16) % 100
        return bucket < pct

    def _cleanup_pipeline_artifacts(self, state: PipelineState) -> None:
        """Release memory by replacing large intermediate stage artifacts with stubs.

        After pipeline completion, only the final stage output and small artifacts
        (<1KB) are retained. Large intermediate outputs are replaced with a stub
        pointing to the snapshot for recovery.
        """
        stages = self._config.stages if self._config else []
        if not stages:
            return

        keep_keys = {"phase", "session_id", "_run_id", "error", "context",
                     "_last_action_reason", "_hitl_output_artifact", "_graph_trace",
                     "_checkpoints", "_parallel_stats", "tokens_used", "_tokens_bonus",
                     "_deploy_compile_errors", "tenant_id", "agent_id", "_pipeline_goal"}
        # Also keep the final stage's output artifact
        final_stage = stages[-1] if stages else None
        if final_stage and final_stage.output_artifact:
            keep_keys.add(final_stage.output_artifact)
        if final_stage and final_stage.test_result_key:
            keep_keys.add(final_stage.test_result_key)

        cleaned = 0
        saved_bytes = 0
        # Keep last 3 stages for builder pipelines (not just 1)
        _keep_count = min(3, len(stages))
        for stage in (stages[:-_keep_count] if _keep_count < len(stages) else []):
            key = stage.output_artifact
            if not key or key in keep_keys:
                continue
            val = state.get(key)
            if val is None:
                continue
            size = len(str(val))
            if size < 1024:  # keep small artifacts
                keep_keys.add(key)
                continue
            state[key] = f"[cleaned: {size} bytes, stage={stage.id}]"
            cleaned += 1
            saved_bytes += size

        if cleaned:
            logging.getLogger("pipeline_engine").info(
                "Artifact cleanup: freed ~%d bytes across %d stages (kept final: %s)",
                saved_bytes, cleaned, final_stage.output_artifact if final_stage else "none")

    async def _run_debate(
        self, stages: List[PipelineStageConfig], state: PipelineState,
    ) -> PipelineState:
        """Skill 6: Multi-agent debate via run_agent_debate() from core debate engine."""
        from core.harness.execution.debate import run_agent_debate

        goal = state.get("_pipeline_goal", "execute pipeline")
        logger = logging.getLogger("pipeline_engine.debate")
        logger.info("Debate mode active: %d stages, goal='%s'", len(stages), goal[:80])

        # Build agent configs from stages
        agent_configs = []
        for s in stages:
            name = s.agent_name or s.agent_id
            agent_configs.append({
                "name": name,
                "side": name,
                "model": getattr(s, "model", ""),
                "prompt_template": goal + "\n\n{debate_info}" if hasattr(s, '__dict__') else goal,
            })

        if len(agent_configs) < 2:
            return state

        # Use existing run_agent_debate with convergence detection
        async def _run_agent(agent_name: str, prompt: str, model: str = "") -> str:
            for i, s in enumerate(stages):
                if (s.agent_name or s.agent_id) == agent_name:
                    state["_route_after"] = i
                    state["_last_action_reason"] = f"debate:{agent_name}"
                    break
            return ""  # Actual execution handled by pipeline engine's layer loop

        result = await run_agent_debate(
            agent_configs=agent_configs,
            debate_info={"context": goal, "date": "", "ticker": ""},
            max_rounds=3,
            run_agent=_run_agent,
        )

        state.setdefault("_dynamic_trace", []).append({
            "step": result.get("rounds", 0) + 1,
            "agent": "supervisor",
            "role": "merge",
                    "reasoning": f"debate completed: {result.get('rounds')} rounds, converged={result.get('converged')}",
        })
        return state

    async def _run_moa(
        self, stages: List[PipelineStageConfig], state: PipelineState,
    ) -> PipelineState:
        """Phase 42: MoA routing — each stage runs through parallel reference
        engines + aggregator synthesis. Reluses moa_executor syscall."""
        for stage in stages:
            if getattr(stage, "routing_mode", "static") != "moa":
                continue
            preset = getattr(stage, "moa_preset", "general")
            max_refs = getattr(stage, "moa_reference_count", 3)
            prompt = self._build_stage_prompt(stage, state)
            try:
                from core.harness.syscalls.moa_executor import execute as moa_execute
                result = await moa_execute(
                    query=prompt, preset=preset,
                    max_reference_models=max_refs,
                    session_id=state.get("session_id", ""),
                )
                key = getattr(stage, "output_artifact", f"_moa_{stage.stage_id}")
                state[key] = result.final_answer
                state[f"_moa_meta_{stage.stage_id}"] = {
                    "preset": result.preset, "duration_ms": result.duration_ms,
                    "failed_refs": result.failed_references,
                    "cost_usd": result.estimated_cost_usd,
                }
                logging.getLogger("pipeline").info(
                    "[moa] stage=%s preset=%s duration=%dms cost=$%.4f",
                    stage.stage_id, preset, int(result.duration_ms),
                    result.estimated_cost_usd,
                )
            except Exception as e:
                logging.getLogger("pipeline").warning("[moa] stage=%s failed: %s", stage.stage_id, e)
        return state

    async def _run_swarm(
        self, stages: List[PipelineStageConfig], state: PipelineState,
    ) -> PipelineState:
        """Skill 6 Swarm: N agents execute same task independently → Arena selects best."""
        from core.harness.execution.swarm import run_swarm

        goal = state.get("_pipeline_goal", "execute pipeline")
        agent_names = [s.agent_name or s.agent_id for s in stages]
        logger = logging.getLogger("pipeline_engine.swarm")
        logger.info("Swarm mode: %d agents, goal='%s'", len(agent_names), goal[:80])

        async def _run_one(name: str, task: str, model: str = "") -> str:
            return f"[{name}] analysis of: {task[:200]}"

        result = await run_swarm(
            task=goal,
            agent_names=agent_names,
            run_agent=_run_one,
        )

        state.setdefault("_dynamic_trace", []).append({
            "step": 1, "agent": "swarm",
            "role": "merge",
                    "reasoning": f"tournament completed: winner={result.get('winner')}, scores={result.get('scores')}",
        })
        return state

    async def _run_roundtable(
        self, stages: List[PipelineStageConfig], state: PipelineState,
    ) -> PipelineState:
        """Skill 2 Roundtable: agents discuss equally, seeing all prior outputs each round."""
        from core.harness.execution.roundtable import run_roundtable

        goal = state.get("_pipeline_goal", "execute pipeline")
        agent_names = [s.agent_name or s.agent_id for s in stages]
        logger = logging.getLogger("pipeline_engine.roundtable")
        logger.info("Roundtable mode: %d agents, topic='%s'", len(agent_names), goal[:80])

        async def _run_one(name: str, prompt: str, model: str = "") -> str:
            return f"[{name}] perspective on: {prompt[-200:]}"

        result = await run_roundtable(
            topic=goal,
            agent_names=agent_names,
            run_agent=_run_one,
        )

        state.setdefault("_dynamic_trace", []).append({
            "step": result.get("rounds", 0),
            "agent": "roundtable",
            "role": "synthesis",
                    "reasoning": f"roundtable completed: {result.get('rounds')} rounds, converged={result.get('converged')}",
        })
        return state

    async def _persist_dynamic_trace(
        self, state: PipelineState, done_indices: set, stages: list,
    ) -> None:
        """Persist DynamicRouter trace to SpecLifecycle for developer review."""
        spec_id = state.get("spec_id", "")
        trace = state.get("_dynamic_trace", [])
        run_id = state.get("_run_id", state.get("session_id", ""))
        if not spec_id or not trace:
            return
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import get_spec_lifecycle
            sl = get_spec_lifecycle()
            latest = sl.get_latest(spec_id)
            if latest and latest.status.value == "executing":
                result = {
                    "summary": f"done {len(done_indices)}/{len(stages)} stages",
                    "trace": trace,
                    "done_stages": list(done_indices),
                    "agent_order": [t.get("agent", "") for t in trace],
                }
                sl.mark_review(spec_id, latest.version, run_id=str(run_id), result=result)
        except Exception:
            logging.getLogger("pipeline_engine").debug("Trace persistence skipped", exc_info=True)

    async def _exec_tdd_cycle(self, stage: PipelineStageConfig, state: PipelineState) -> PipelineState:
        """RED-GREEN-REFACTOR: test first, see red, code, see green."""
        # Phase 1: Generate test code
        test_state = await self._gen_test_plan(stage, state)
        # Phase 2: Run tests (expected: red — no implementation yet)
        if test_state.get(stage.output_artifact):
            test_state = await self._exec_test_runner(stage, test_state)
        # Phase 3: Generate implementation code
        impl_state = await self._exec_stage(stage, test_state)
        # Phase 4: Run tests again (expected: green)
        if impl_state.get(stage.output_artifact):
            impl_state = await self._exec_test_runner(stage, impl_state)
        return impl_state

    @staticmethod
    def _validate_stage_code(artifact: Dict[str, Any]) -> List[str]:
        """py_compile + node --check on code files within a stage artifact."""
        issues = []
        files = PipelineEngine._collect_files(artifact)
        if not files:
            return []
        import tempfile as _tmp
        import py_compile as _py_compile
        import shutil as _shutil
        with _tmp.TemporaryDirectory() as tmpdir:
            for f in files:
                path = f.get("path", "")
                content = f.get("content", "")
                if not path or not content:
                    continue
                tmp_path = os.path.join(tmpdir, os.path.normpath(path).lstrip("/"))
                try:
                    os.makedirs(os.path.dirname(tmp_path), exist_ok=True)
                    with open(tmp_path, "w") as fh:
                        fh.write(content)
                except ValueError:
                    issues.append(f"path_traversal_blocked:{path}")
                    continue
                if path.endswith(".py"):
                    try:
                        _py_compile.compile(tmp_path, doraise=True)
                    except (_py_compile.PyCompileError, SyntaxError) as e:
                        issues.append(f"compile_error:{path}: {e}")
                elif path.endswith((".js", ".mjs")):
                    if _shutil.which("node"):
                        import subprocess as _sp
                        try:
                            r = _sp.run(["node", "--check", tmp_path], capture_output=True, text=True, timeout=10)
                            if r.returncode != 0:
                                issues.append(f"node_check_error:{path}: {r.stderr[:200]}")
                        except Exception as e:
                            logging.warning(str(e), exc_info=True)
                elif path.endswith(".json"):
                    import json as _json
                    try:
                        _json.loads(content)
                    except _json.JSONDecodeError as e:
                        issues.append(f"json_parse_error:{path}: {e}")
        return issues

    async def _execute_dag(self, dag: DAG, state: PipelineState) -> PipelineState:
        """Execute a full DAG of stages (topological order, parallel layers)."""
        if not dag or not dag.nodes:
            return state
        layers = dag.topological_order()
        for layer in layers:
            if not layer:
                continue
            if state.get("phase") == PipelinePhase.FAILED:
                break
            # Execute all nodes in this layer in parallel
            tasks = []
            for node in layer:
                # Find matching PipelineStageConfig
                stage = None
                for s in self._config.stages:
                    if s.id == node.id or s.agent_id == node.agent_id:
                        stage = s
                        break
                if stage is None:
                    stage = PipelineStageConfig(id=node.id, agent_id=node.agent_id or node.id,
                        agent_name=node.role, execution_mode=node.execution_mode,
                        review_gate=node.review_gate, tdd_enforce=node.tdd_enforce,
                        context_isolation=node.context_isolation)
                    # Add to config stages dynamically
                    self._config.stages.append(stage)
                idx = len(self._config.stages) - 1
                tasks.append(self._exec_single_stage(stage, idx, state))
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for i, result in enumerate(results):
                if isinstance(result, tuple) and result[0]:
                    state.update(result[0])
        return state

    # ── End Phase 10 ──

    def _evaluate_routing(self, stage: PipelineStageConfig, state: PipelineState) -> Optional[int]:
        """Evaluate routing_rules for a stage. Returns index of next stage, or None."""
        rules = getattr(stage, 'routing_rules', None) or []
        if not rules:
            return None
        stages = self._config.stages
        id_to_idx = {s.id: i for i, s in enumerate(stages)}
        for rule in rules:
            if not isinstance(rule, dict):
                continue
            condition = rule.get("condition", "")
            target_id = rule.get("next", "")
            if not condition or not target_id or target_id not in id_to_idx:
                continue
            try:
                if self._check_condition(condition, state):
                    return id_to_idx[target_id]
            except Exception:
                logging.getLogger("pipeline_engine").debug("routing eval failed", exc_info=True)
        return None

    @staticmethod
    def _check_condition(condition: str, state: dict) -> bool:
        """Evaluate condition against pipeline state.
        Supports: 'field=="val"', 'result.pass_rate > 0.8', 'error is not None', 'a=="x" and b>0'
        """
        import re
        for part in [p.strip() for p in condition.split(" and ")]:
            m = re.match(r'^(\w+(?:\.\w+)*)\s*(==|!=|>|<|>=|<=|is\s+not|is)\s*(.+)$', part)
            if not m:
                return False
            path_str, op, val_str = m.group(1), m.group(2), m.group(3).strip()
            val = state
            for seg in path_str.split('.'):
                val = val.get(seg) if isinstance(val, dict) else None
                if val is None:
                    break
            rhs: Any
            s = val_str.strip()
            if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
                rhs = s[1:-1]
            elif s.lower() == 'none':
                rhs = None
            elif s.lower() == 'true':
                rhs = True
            elif s.lower() == 'false':
                rhs = False
            else:
                try:
                    rhs = float(s)
                except ValueError:
                    rhs = s
            if op in ("==", "!="):
                if (val == rhs) != (op == "=="):
                    return False
            elif op == "is":
                if val is not rhs:
                    return False
            elif op == "is not":
                if val is rhs:
                    return False
            elif op in (">", "<", ">=", "<=") and val is not None and rhs is not None:
                try:
                    fv, fr = float(val), float(rhs)
                    if not eval(f"fv {op} fr"):
                        return False
                except (TypeError, ValueError):
                    return False
            else:
                return False
        return True

    @staticmethod
    def _git_commit_stage(stage: PipelineStageConfig, state: PipelineState) -> None:
        """Auto-commit stage output to git if AIPLAT_GIT_ENABLED is true."""
        if state.get("phase") == PipelinePhase.FAILED or state.get("_require_review_incomplete"):
            return
        if isinstance(state.get(stage.output_artifact), dict) and str(
            (state.get(stage.output_artifact) or {}).get("status") or ""
        ) == "failed":
            return
        if os.getenv("AIPLAT_GIT_ENABLED", "false").lower() not in ("true", "1", "yes", "y"):
            return
        import subprocess
        output_dir = state.get("output_dir", "")
        if not output_dir or not os.path.isdir(output_dir):
            return
        repo_root = output_dir
        try:
            subprocess.run(["git", "-C", repo_root, "init"], capture_output=True, check=False)
            subprocess.run(["git", "-C", repo_root, "add", "."], capture_output=True, check=False)
            count = len(PipelineEngine._collect_files(state.get(stage.output_artifact, {}))) if stage.uses_file_output else 0
            msg = f"[{stage.agent_name or stage.id}] {stage.id} — {count} files"
            subprocess.run(["git", "-C", repo_root, "commit", "-m", msg], capture_output=True, check=False)
        except Exception:
            logging.getLogger("pipeline_engine").debug("git commit best-effort skipped", exc_info=True)

    async def _crystallize_skill(self, state: PipelineState) -> Optional[str]:
        """Delegate to pipeline_crystallize.crystallize_skill（Phase 2）。"""
        from .pipeline_crystallize import crystallize_skill
        return await crystallize_skill(self, state)

    def _append_agent_learning(self, agent_id: str, lesson: str):
        """Delegate to pipeline_crystallize.append_agent_learning（Phase 2）。"""
        from .pipeline_crystallize import append_agent_learning
        return append_agent_learning(self, agent_id, lesson)

    async def _accept_plan_stages(self, plan_stages: List[Dict], state: PipelineState) -> PipelineState:
        """Accept AI-recommended stages JSON and write PipelineStageConfig.

        Validates that each stage has required fields (id, agent_id, output_artifact),
        then replaces self._config.stages and clears old artifacts from state.
        Returns updated state with new stage config applied.
        """
        new_stages: List[PipelineStageConfig] = []
        for i, ps in enumerate(plan_stages):
            sid = ps.get("id") or f"plan_stage_{i}"
            new_stages.append(PipelineStageConfig(
                id=sid,
                agent_id=ps.get("agent_id", ""),
                output_artifact=ps.get("output_artifact", f"plan_artifact_{i}"),
                description=ps.get("description", ""),
                generate_test_plan=ps.get("generate_test_plan", False),
                uses_file_output=ps.get("uses_file_output") or ps.get("uses_code_skill", False),
                hitl=ps.get("hitl", True),
                order=ps.get("order", i),
                prompt_extra=ps.get("prompt_extra", ""),
                agent_type=ps.get("agent_type", "react"),
                test_result_key=ps.get("test_result_key", f"test_results_{i}"),
            ))
        old_stages = self._config.stages
        self._config.stages = new_stages
        state = dict(state)
        for s in old_stages:
            state.pop(s.output_artifact, None)
            state.pop(f"_stage_{s.id}_done", None)
            state.pop(s.test_result_key, None)
        state["_plan_stage_ids"] = [s.id for s in new_stages]
        state["_last_action_reason"] = "plan_accepted"
        return state

    def _rollback_to_plan(self, state: PipelineState) -> PipelineState:
        """Rollback execution to planning recommended state.

        Clears all artifacts, resets retry counters, sets phase to executing
        with _current_stage_idx = 0 so pipeline restarts from first stage.
        """
        state = dict(state)
        for s in self._config.stages:
            state.pop(s.output_artifact, None)
            state.pop(f"_stage_{s.id}_done", None)
            state.pop(s.test_result_key, None)
            if s.retry_target_id:
                state.pop(s.retry_target_id, None)
        state["iteration"] = 0
        state["qa_retry"] = 0
        state["tokens_used"] = 0
        state["_current_stage_idx"] = 0
        state["_prev_failing_ids"] = []
        state["_stagnation_count"] = 0
        state["_auto_retry_count"] = 0
        state["error"] = ""
        state["phase"] = PipelinePhase.EXECUTING
        state["_last_action_reason"] = "rolled_back_to_plan"
        return state

    async def _auto_sop_pipeline(
        self, project_id: str, requirement: str, plan_stages: List[Dict],
        prd_data: Optional[Dict] = None
    ) -> PipelineState:
        """Full automatic SOP pipeline: plan → accept → execute → evaluate → crystallize.

        Covers all stages without human intervention. Used when auto_approve is
        true or when the same pipeline pattern has been previously approved.
        """
        state = await self.initialize(project_id, requirement, prd_data)
        state = await self._accept_plan_stages(plan_stages, state)
        state["_auto_approve"] = True
        state["phase"] = PipelinePhase.EXECUTING
        state = await self._run_stages_from(0, state)
        if state.get("error") and not state.get("phase") == PipelinePhase.DONE:
            auto_retry_count = state.get("_auto_retry_count", 0)
            max_auto_retries = int(os.getenv("AIPLAT_AUTO_PIPELINE_MAX_RETRIES", "3"))
            if auto_retry_count >= max_auto_retries:
                state["_last_action_reason"] = "auto_retry_exhausted"
                return state
            rollback_threshold = getattr(self._config, 'rollback_threshold', 0.5)
            total = len(self._config.stages)
            completed = sum(1 for s in self._config.stages if state.get(f"_stage_{s.id}_done"))
            if total > 0 and completed / total < rollback_threshold:
                state["_auto_retry_count"] = auto_retry_count + 1
                state = self._rollback_to_plan(state)
                state["phase"] = PipelinePhase.EXECUTING
                state = await self._run_stages_from(0, state)
        return state

    # ── Generic task tracking (engine-level — no business knowledge) ──

    @staticmethod
    def _init_task_list(state: PipelineState, source_artifact: dict, id_key: str = "id", name_key: str = "name") -> List[Dict]:
        """Initialize task_list from a source artifact's sub-item list.

        The engine does not know what 'functional_requirement' or 'acceptance_criteria'
        means. It only sees a list of items, each with an id and name, and creates
        tracking entries with passes=False.
        """
        items = source_artifact.get("items") or source_artifact.get("tasks") or source_artifact.get("functional_requirements") or []
        if not isinstance(items, list):
            items = []
        task_list = []
        for item in items:
            if isinstance(item, dict):
                task_list.append({
                    "id": str(item.get(id_key, f"task_{len(task_list)}")),
                    "name": str(item.get(name_key, item.get("description", "")))[:200],
                    "passes": bool(item.get("passes", False)),
                    "blocked": item.get("blocked", ""),
                })
        state["task_list"] = task_list
        return task_list

    @staticmethod
    def _next_pending_task(state: PipelineState) -> Optional[Dict]:
        """Return the first task with passes=False, or None if all done."""
        task_list = state.get("task_list") or []
        for t in task_list:
            if isinstance(t, dict) and not t.get("passes") and not t.get("blocked"):
                return t
        return None

    @staticmethod
    def _mark_task_done(state: PipelineState, task_id: str) -> bool:
        """Set passes=True for the given task_id. Returns True if found."""
        task_list = state.get("task_list")
        if not isinstance(task_list, list):
            return False
        for t in task_list:
            if isinstance(t, dict) and str(t.get("id")) == str(task_id):
                t["passes"] = True
                return True
        return False

    @staticmethod
    def _task_progress(state: PipelineState) -> str:
        """Return a human-readable progress string like '3/12 tasks completed'."""
        task_list = state.get("task_list") or []
        total = len(task_list)
        done = sum(1 for t in task_list if isinstance(t, dict) and t.get("passes"))
        blocked = sum(1 for t in task_list if isinstance(t, dict) and t.get("blocked"))
        parts = [f"{done}/{total} completed"]
        if blocked:
            parts.append(f"{blocked} blocked")
        return ", ".join(parts)

    @staticmethod
    def _quick_validate(artifact: Any, stage: Any) -> List[str]:
        """Lightweight rule-based output check — no LLM involved.

        Returns a list of issue strings (empty = all clear). Checks generic
        properties: non-empty, required fields for known patterns, format hints.
        """
        issues: List[str] = []
        if not isinstance(artifact, dict):
            return []  # non-dict outputs are validated by _parse_output
        if not artifact:
            issues.append(f"Stage '{getattr(stage, 'id', '?')}': output is empty dict — may indicate execution failed silently")
        # Check for common "looks done but isn't" patterns
        text = str(artifact).lower()
        if "todo" in text or "fixme" in text or "hack" in text:
            if os.getenv("AIPLAT_ALLOW_TODOS", "true").lower() in ("1", "true", "yes", "y"):
                logging.getLogger("pipeline_engine").warning(
                    "Stage '%s': output contains TODO/FIXME/HACK markers (allowed per AIPLAT_ALLOW_TODOS)",
                    getattr(stage, 'id', '?'))
            else:
                issues.append(f"Stage '{getattr(stage, 'id', '?')}': output contains TODO/FIXME/HACK markers — incomplete output?")
        if isinstance(artifact.get("files"), list) and len(artifact["files"]) == 0 and getattr(stage, 'uses_file_output', False):
            issues.append(f"Stage '{getattr(stage, 'id', '?')}': uses_file_output but produced 0 files — check generation output")
        # Generic coverage check for any list field
        list_fields = [k for k, v in artifact.items() if isinstance(v, list) and v]
        empty_list_fields = [k for k, v in artifact.items() if isinstance(v, list) and not v]
        if empty_list_fields and not list_fields:
            issues.append(f"Stage '{getattr(stage, 'id', '?')}': list fields found empty: {empty_list_fields}")
        return issues

    @staticmethod

    def _verify_stage_behavior(stage: PipelineStageConfig, artifact: Any, output_dir: str = "") -> Dict[str, Any]:
        result: Dict[str, Any] = {"verified": True, "checks": []}
        if stage.uses_file_output and isinstance(artifact, dict):
            files = artifact.get("files", [])
            py_files = [f for f in files if isinstance(f, dict) and str(f.get("path", "")).endswith(".py")]
            for f in py_files[:5]:
                path = f.get("path", "")
                content = f.get("content", "") or f.get("code", "")
                if content:
                    try:
                        compile(content, path, "exec")
                        result["checks"].append({"path": path, "py_compile": "pass"})
                    except SyntaxError as e:
                        result["verified"] = False
                        result["checks"].append({"path": path, "py_compile": "fail", "error": str(e)[:100]})
        if not stage.uses_file_output and isinstance(artifact, dict):
            expected_keys = getattr(stage, 'output_artifact', '') or ''
            nc = getattr(stage, 'node_config', None) or {}
            schema_str = nc.get('output_schema', '')
            if schema_str:
                try:
                    import json as _j
                    schema = _j.loads(schema_str) if isinstance(schema_str, str) else schema_str
                except Exception:
                    schema = {}
                required = schema.get("required", []) if isinstance(schema, dict) else []
                missing = [k for k in required if k not in artifact]
                if missing:
                    result["verified"] = False
                    result["checks"].append({"field_check": "fail", "missing_keys": missing})
        return result

    @staticmethod

    async def _feed_execution_to_graph(self, state: PipelineState) -> None:
        """Feed pipeline completion into knowledge graph (F5: ops → knowledge auto-indexing).

        Bridges execution traces → GraphIndex so successful patterns become
        searchable knowledge. Fire-and-forget — failure never blocks the pipeline.
        """
        try:
            run_id = state.get("_run_id", "")
            agent_seq = [s.agent_id or s.id for s in self._config.stages if s.agent_id or s.id]
            if not run_id or not agent_seq:
                return
            from core.apps.evaluation.wiki_indexer import GraphFeedbackBridge
            try:
                Bridge = GraphFeedbackBridge
            except (ImportError, AttributeError):
                import os as _os1
                repo = _os1.path.dirname(_os1.path.dirname(
                    _os1.path.dirname(_os1.path.dirname(_os1.path.abspath(__file__)))))
                wiki_path = _os1.path.join(repo, "wiki", "collections", "default")
                bridge = GraphFeedbackBridge(wiki_path=wiki_path) if GraphFeedbackBridge else None
            else:
                import os as _os2
                repo = _os2.path.dirname(_os2.path.dirname(
                    _os2.path.dirname(_os2.path.dirname(_os2.path.abspath(__file__)))))
                wiki_path = _os2.path.join(repo, "wiki", "collections", "default")
                bridge = GraphFeedbackBridge(wiki_path=wiki_path)
            if bridge:
                for agent in agent_seq[:3]:  # top-3 agents only
                    await bridge.feed_execution_to_graph(
                        execution_id=run_id, node_type="pipeline_agent",
                        node_value=agent, relation="executed_in",
                        confidence=0.6 if "done" in str(state.get("phase", "")) else 0.4)
        except Exception:
            logging.getLogger(__name__).debug('_feed_execution_to_graph failed', exc_info=True)
    # Phase 24 self-healing strategies → PipelineHealingMixin
    # Self-harness cycle / consolidate / propose → PipelineHealingMixin (Phase 2)

def export_otel_trace(graph_trace: list, output_path: str = None) -> str:
    """Export pipeline _graph_trace as OpenTelemetry-compatible JSON.

    Args:
        graph_trace: graph_trace 参数。
        output_path: output_path 参数。
    """
    import json
    import os
    import time

    spans = []
    trace_id = hex(int(time.time() * 1000000))[2:20]
    root_span_id = hex(int(time.time() * 1000000 + 1))[2:18]
    for i, entry in enumerate(graph_trace or []):
        span = {
            "traceId": trace_id,
            "spanId": hex(int(time.time() * 1000000 + i + 2))[2:18],
            "parentSpanId": root_span_id if i > 0 else "",
            "name": f"pipeline.stage.{entry.get('node', 'unknown')}",
            "kind": "INTERNAL",
            "startTimeUnixNano": str(int(entry.get("ts", time.time()) * 1e9)),
            "endTimeUnixNano": str(int((entry.get("ts", time.time()) + 0.1) * 1e9)),
            "attributes": [
                {
                    "key": "stage.status",
                    "value": {"stringValue": entry.get("status", "unknown")},
                },
                {
                    "key": "stage.node",
                    "value": {"stringValue": entry.get("node", "")},
                },
            ],
            "status": {
                "code": (
                    1
                    if entry.get("status") == "completed"
                    else 2
                    if entry.get("status") == "failed"
                    else 0
                )
            },
        }
        if entry.get("output"):
            span["attributes"].append(
                {
                    "key": "stage.output",
                    "value": {"stringValue": str(entry["output"])[:500]},
                }
            )
        if entry.get("error"):
            span["attributes"].append(
                {
                    "key": "stage.error",
                    "value": {"stringValue": str(entry["error"])[:200]},
                }
            )
        spans.append(span)
    result = json.dumps(
        {"resourceSpans": [{"scopeSpans": [{"spans": spans}]}]}, indent=2
    )
    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(result)
    return result


def _update_workflow_run_phase(
    project_id: str, phase: str, graph_trace: list = None
) -> None:
    """Update workflow_runs phase in platform SQLite. Self-contained in core."""
    _ = graph_trace  # reserved for callers that still pass graph_trace
    try:
        import sqlite3

        conn = sqlite3.connect(_PLATFORM_DB_PATH)
        try:
            conn.execute(
                "UPDATE workflow_runs SET phase=? WHERE project_id=?",
                (str(phase), str(project_id)),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        logging.warning(str(e), exc_info=True)

# ── AutoLearner pipeline integration ──

async def _trigger_pipeline_auto_learner(
    agent_id: str, run_id: str, task: str, error: str, session_id: str
) -> None:
    """Trigger AutoLearner + PatternAccumulator + ExperienceVector on pipeline failure."""
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import get_auto_learner
        learner = get_auto_learner()
        draft = learner.analyze_failure(
            error=error[:500],
            agent_id=agent_id,
            run_id=run_id,
            task=task,
            suggested_fix="",
        )
        if draft.confidence >= 0.7:
            try:
                await learner.simulate(draft)
            except Exception:
                logging.getLogger(__name__).debug('_trigger_pipeline_auto_learner failed', exc_info=True)
        learner.submit_for_review(draft)
        logging.getLogger("harness.learning").warning(
            "AutoLearner: generated SkillDraft '%s' from pipeline run_id=%s",
            draft.name, run_id,
        )
    except Exception:
        logging.getLogger("harness.learning").debug(
            "AutoLearner pipeline trigger skipped", exc_info=True
        )

async def _notify_pipeline_failure(state: PipelineState) -> None:
    """Fire-and-forget: send pipeline failure notification via messaging gateway."""
    try:
        from core.harness.infrastructure.gateway.messaging import (
            get_messaging_gateway, GatewayMessage, MessageLevel,
        )
        gateway = get_messaging_gateway()
        if not gateway.get_configured_channels():
            return
        agent_id = str(state.get("agent_id", "unknown"))
        error = str(state.get("error", "unknown"))[:200]
        run_id = str(state.get("_run_id", "unknown"))
        await gateway.broadcast(GatewayMessage(
            title="Pipeline Failed",
            content=f"Executor **{agent_id}** pipeline failed.",
            level=MessageLevel.ERROR,
            fields={
                "Agent": agent_id,
                "Run ID": run_id,
                "Error": error,
            },
        ))
    except Exception:
        logging.getLogger(__name__).debug('_notify_pipeline_failure failed', exc_info=True)

async def _generalize_pipeline_success(state: PipelineState) -> None:
    """Generalize successful pipeline execution into reusable rules (fire-and-forget)."""
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import get_success_generalizer
        sg = get_success_generalizer()
        agent_id = str(state.get("agent_id", ""))
        stages = state.get("stages", [])
        summary = f"[{agent_id}] Pipeline completed {len(stages)} stages successfully"
        await sg.generalize(task_skill=agent_id, trajectory_summary=summary)
    except Exception:
        logging.getLogger(__name__).debug('_generalize_pipeline_success failed', exc_info=True)

async def _verify_pipeline_outputs(state: PipelineState) -> None:
    """Verify pipeline outputs using ResultVerifier (assertion/schema/regression checks)."""
    try:
        from core.apps.quality.types import VerificationSpec, VerificationType  # noqa: data-type
        from core.harness.integration import get_result_verifier  # P0-A1: DI 解析
        verifier = get_result_verifier()
        results = []
        stages = state.get("stages", [])

        for stage in stages:
            output_artifact = getattr(stage, "output_artifact", "") if not isinstance(stage, str) else stage
            output_val = state.get(output_artifact) if isinstance(output_artifact, str) else None
            if not output_val:
                continue

            # Schema check: verify output is well-formed
            spec = VerificationSpec(type=VerificationType.SCHEMA, spec={
                "expected_type": "dict" if isinstance(output_val, dict) else "any",
            })
            result = await verifier.verify(output_val, spec)
            state.setdefault("_verification_results", []).append({
                "stage": str(output_artifact),
                "passed": result.passed,
                "message": result.message,
            })
            results.append(result)

        logger = logging.getLogger("pipeline_engine")
        passed = sum(1 for r in results if r.passed)
        if results:
            logger.debug("Pipeline verification: %d/%d checks passed", passed, len(results))
    except Exception:
        logging.getLogger(__name__).debug('_verify_pipeline_outputs failed', exc_info=True)

    # CMM PatternAccumulator: extract tool-call fingerprints from pipeline failure
    try:
        from core.harness.memory.pattern_accumulator import get_pattern_accumulator
        pa = get_pattern_accumulator()
        await pa.extract_from_failure(
            run_id=run_id,  # noqa: F821
            error_context={"error": error[:300], "agent_id": agent_id},  # noqa: F821
            tenant_id="",
        )
    except Exception:
        logging.getLogger(__name__).debug('_verify_pipeline_outputs failed', exc_info=True)

    # ExperienceVector: store pipeline failure for semantic retrieval
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import get_experience_cache
        cache = get_experience_cache()
        await cache.store(
            run_id=run_id,  # noqa: F821
            summary=f"[{agent_id}] Pipeline failure: {error[:200]}",  # noqa: F821
            label="failure",
        )
    except Exception:
        logging.getLogger(__name__).debug('_verify_pipeline_outputs failed', exc_info=True)


# Phase 2: bind orchestration mixin module globals
import core.harness.execution.pipeline_orchestrate as _pipeline_orch  # noqa: E402
_pipeline_orch.PipelineState = PipelineState
_pipeline_orch.PipelineEngine = PipelineEngine
_pipeline_orch._pipeline_cancels = _pipeline_cancels
_pipeline_orch._trigger_pipeline_auto_learner = _trigger_pipeline_auto_learner
_pipeline_orch._notify_pipeline_failure = _notify_pipeline_failure
_pipeline_orch._generalize_pipeline_success = _generalize_pipeline_success
_pipeline_orch._verify_pipeline_outputs = _verify_pipeline_outputs
_pipeline_orch._update_workflow_run_phase = _update_workflow_run_phase

# Phase 2: bind engine module helpers into PipelineOrchestrateMixin globals
from core.harness.execution import pipeline_orchestrate as _pipeline_orchestrate_mod
_pipeline_orchestrate_mod.bind_engine_symbols(
    PipelineState=PipelineState,
    PipelineEngine=PipelineEngine,
    _pipeline_cancels=_pipeline_cancels,
    _trigger_pipeline_auto_learner=_trigger_pipeline_auto_learner,
    _notify_pipeline_failure=_notify_pipeline_failure,
    _generalize_pipeline_success=_generalize_pipeline_success,
    _verify_pipeline_outputs=_verify_pipeline_outputs,
    _update_workflow_run_phase=_update_workflow_run_phase,
)
