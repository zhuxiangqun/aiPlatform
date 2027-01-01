"""Pipeline orchestration mixin（从 pipeline_engine 迁出，Phase 2）。

职责：run 入口、HITL resume、多 stage 调度、dynamic routing、review gate、单 stage 执行包装。
非目标：stage skill 实现、deploy 路径、crystallize、healing 策略体。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple, TYPE_CHECKING

from core.harness.execution.phase import PipelinePhase
from core.harness.execution.pipeline_event_bus import _event_bus, get_event_bus
from core.harness.execution.pipeline_registry import (
    register_pipeline,
    unregister_pipeline,
)
from core.schemas_builder import PipelineConfig, PipelineStageConfig

logger = logging.getLogger("pipeline_engine")

if TYPE_CHECKING:
    from core.harness.execution.pipeline_engine import PipelineEngine, PipelineState

# Filled by pipeline_engine after class load (avoids circular import).
PipelineState = None  # type: ignore[misc, assignment]
PipelineEngine = None  # type: ignore[misc, assignment]
_pipeline_cancels = None  # type: ignore[misc, assignment]
_trigger_pipeline_auto_learner = None  # type: ignore[misc, assignment]
_notify_pipeline_failure = None  # type: ignore[misc, assignment]
_generalize_pipeline_success = None  # type: ignore[misc, assignment]
_verify_pipeline_outputs = None  # type: ignore[misc, assignment]
_update_workflow_run_phase = None  # type: ignore[misc, assignment]


def bind_engine_symbols(**kwargs: Any) -> None:
    """Bind pipeline_engine module helpers into this mixin's globals.

    Args:
        **kwargs: 符号名 → 对象（PipelineState / 取消表 / 通知函数等）。
    """
    g = globals()
    for k, v in kwargs.items():
        g[k] = v


class PipelineOrchestrateMixin:
    """PipelineEngine 的编排调度 mixin。"""

    async def run(self, project_id: str, initial_state: Dict[str, Any]) -> None:
        """Event-driven pipeline main loop — the entire lifecycle runs here.
        Args:
            project_id: project 标识。
            initial_state: initial_state 参数。
        """
        register_pipeline(project_id, self)
        self._state = initial_state
        self._state.setdefault("phase", "executing")
        self._state.setdefault("project_id", project_id)
        self._state["started_at"] = __import__("datetime").datetime.now().isoformat()
        try:
            if self._persist_callback:
                self._persist_callback(dict(self._state))
            idx = int(self._state.get("_current_stage_idx", 0) or 0)
            total = len(self._config.stages)
            while idx < total and not self._shutdown_requested:
                self._state["_current_stage_idx"] = idx
                stage = self._config.stages[idx]
                # C1/C2: input gate for event-driven run() path (bypasses _dispatch_execute)
                try:
                    from core.harness.execution.stage_handoff import (
                        apply_gate_failure,
                        gate_check,
                        is_schema_gate_pause,
                        try_resume_schema_gate,
                    )
                    _in = gate_check(stage, self._state, phase="input")
                    if not _in.get("ok") and not _in.get("skipped"):
                        _paused = apply_gate_failure(
                            self._state, stage, _in, stages=self._config.stages
                        )
                        if self._persist_callback:
                            self._persist_callback(dict(self._state))
                        if _paused or self._state.get("phase") == "paused":
                            # C2: approve after human patch → re-check; never skip stage
                            _input_gate_cleared = False
                            while not self._shutdown_requested:
                                await self._wait_for_hitl()
                                # 为什么：force_terminate 唤醒后禁止当成 gate 放行
                                if self._shutdown_requested:
                                    break
                                if str(self._state.get("phase") or "") == "failed":
                                    break
                                if self._reject_feedback:
                                    self._invalidate_downstream(idx)
                                    self._state["_reject_feedback"] = self._reject_feedback
                                    break
                                if is_schema_gate_pause(self._state):
                                    _res = try_resume_schema_gate(
                                        self._state,
                                        stage,
                                        stages=self._config.stages,
                                    )
                                    if self._persist_callback:
                                        self._persist_callback(dict(self._state))
                                    if _res.get("ok"):
                                        _input_gate_cleared = True
                                        break
                                    continue
                                # Unexpected approve without schema marker — do not skip
                                _input_gate_cleared = True
                                break
                            if self._reject_feedback:
                                continue
                            if str(self._state.get("phase") or "") == "failed":
                                break
                            if not _input_gate_cleared:
                                continue
                            # cleared → fall through and execute this stage
                        elif str(self._state.get("phase") or "") == "failed":
                            break
                        elif _in.get("action"):
                            break
                except Exception:
                    logging.getLogger(__name__).debug(
                        "run() input gate skipped", exc_info=True
                    )
                # Execute via the same dispatcher _run_stages_from uses
                if getattr(stage, 'skill_name', ''):
                    self._state = await self._run_stage_skill(stage, self._state)
                else:
                    self._state = await self._exec_stage(stage, self._state)
                # 为什么：run() 直调 skill，不经 _exec_single_stage 的 while；
                # upstream_coverage / generation_contract 打回会 pop 产物并设
                # _constraint_retry_pending——此处必须同阶段重跑，否则空推进下一阶段
                # （表现：HITL 阶段被跳过、无 output_artifact 卡/无暂停）。
                _constraint_retries = 0
                try:
                    _max_constraint = int(
                        os.getenv("AIPLAT_MAX_CONSTRAINT_RETRIES", "3") or "3"
                    )
                except (TypeError, ValueError):
                    _max_constraint = 3
                while (
                    self._state.get("_constraint_retry_pending")
                    and _constraint_retries < _max_constraint
                    and not self._shutdown_requested
                ):
                    self._state.pop("_constraint_retry_pending", None)
                    self._state["error"] = ""
                    _constraint_retries += 1
                    self._state["_constraint_retry_count"] = _constraint_retries
                    logging.getLogger("pipeline_engine").warning(
                        "run() constraint_retry stage=%s attempt=%s/%s reason=%s",
                        getattr(stage, "id", ""),
                        _constraint_retries,
                        _max_constraint,
                        self._state.get("_last_action_reason") or "",
                    )
                    if getattr(stage, "skill_name", ""):
                        self._state = await self._run_stage_skill(stage, self._state)
                    else:
                        self._state = await self._exec_stage(stage, self._state)
                if self._state.get("_constraint_retry_pending"):
                    # 打回次数用尽仍未收敛：fail-closed，禁止空产物放行
                    self._state.pop("_constraint_retry_pending", None)
                    self._state["phase"] = PipelinePhase.FAILED
                    self._state["error"] = (
                        str(self._state.get("error") or "").strip()
                        or "constraint_retry_exhausted"
                    )
                    self._state["_last_action_reason"] = "constraint_retry_exhausted"
                # C1: output gate after direct skill/exec (event-driven path)
                try:
                    from core.harness.execution.stage_handoff import (
                        apply_gate_failure,
                        gate_check,
                        write_stage_handoff,
                    )
                    # Ensure handoff exists before handoff_required check
                    write_stage_handoff(
                        self._state,
                        stage=stage,
                        artifact_key=str(getattr(stage, "output_artifact", "") or ""),
                        stages=self._config.stages,
                    )
                    _out = gate_check(stage, self._state, phase="output")
                    if not _out.get("ok") and not _out.get("skipped"):
                        apply_gate_failure(
                            self._state, stage, _out, stages=self._config.stages
                        )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "run() output gate skipped", exc_info=True
                    )
                # Check for HITL pause (stage.hitl review OR C2 schema_gate)
                if self._state.get("phase") == "paused":
                    # 为什么：上轮驳回反馈已注入本阶段重跑；暂停后人审给新意见，旧反馈一次性清掉
                    self._reject_feedback = ""
                    if isinstance(self._state, dict):
                        self._state.pop("_reject_feedback", None)
                    if self._persist_callback:
                        self._persist_callback(dict(self._state))
                    _log_engine = __import__("logging").getLogger("pipeline_engine")
                    _log_engine.warning("v3.3 HITL paused: stage=%s idx=%d",
                        self._state.get("_hitl_stage_id", "?"), idx)
                    # 为什么：暂停点也写 Session，避免只在 approve/reject 才可见
                    try:
                        self._audit_hitl(
                            self._state if isinstance(self._state, dict) else {},
                            "hitl_paused",
                            detail=f"stage={self._state.get('_hitl_stage_id', '?')} idx={idx}",
                        )
                    except Exception:
                        _log_engine.debug("HITL pause session note skipped", exc_info=True)
                    from core.harness.execution.stage_handoff import (
                        is_schema_gate_pause,
                        try_resume_schema_gate,
                    )
                    _schema_out_pause = is_schema_gate_pause(self._state)
                    while not self._shutdown_requested:
                        await self._wait_for_hitl()
                        # 为什么：force_terminate 会 set resume_event；唤醒后必须先看关机，
                        # 否则会被当成「审批通过」推进下一阶段（第一次强制重建像续跑）。
                        if self._shutdown_requested:
                            break
                        if str(self._state.get("phase") or "") == "failed":
                            break
                        if self._reject_feedback:
                            _log_engine.warning(
                                "v3.3 HITL rejected: invalidating from idx=%d", idx
                            )
                            self._invalidate_downstream(idx)
                            # 确保重跑读得到驳回意见（instance ↔ state）
                            self._state["_reject_feedback"] = self._reject_feedback
                            # idx stays — re-run current stage
                            break
                        if _schema_out_pause or is_schema_gate_pause(self._state):
                            # C2: approve after patching output → re-validate before advance
                            _res = try_resume_schema_gate(
                                self._state,
                                stage,
                                stages=self._config.stages,
                            )
                            if self._persist_callback:
                                self._persist_callback(dict(self._state))
                            if _res.get("ok"):
                                idx += 1
                                break
                            _schema_out_pause = True
                            continue
                        # Normal stage.hitl approve → next stage
                        idx += 1
                        break
                elif str(self._state.get("phase") or "") == "failed":
                    break
                else:
                    # 为什么：HITL 阶段若产物被 coverage/contract 打回 pop 掉且未重跑成功，
                    # phase 仍可能是 executing——禁止空推进（HITL 卡消失）。
                    _art_key = str(getattr(stage, "output_artifact", "") or "").strip()
                    if (
                        bool(getattr(stage, "hitl", False))
                        and _art_key
                        and not self._state.get(_art_key)
                    ):
                        self._state["phase"] = PipelinePhase.FAILED
                        self._state["error"] = (
                            str(self._state.get("error") or "").strip()
                            or f"missing artifact after stage {stage.id}: {_art_key}"
                        )
                        self._state["_last_action_reason"] = "missing_artifact_after_stage"
                        logging.getLogger("pipeline_engine").error(
                            "run() refuse advance: stage=%s missing artifact=%s",
                            getattr(stage, "id", ""),
                            _art_key,
                        )
                        break
                    idx += 1
            # 为什么：缺产物/打回耗尽已标 failed 时禁止再盖成 done（否则 UI 像「跑完」实则无 architecture）
            if (
                not self._shutdown_requested
                and str(self._state.get("phase") or "") != "failed"
                and self._state.get("phase") != PipelinePhase.FAILED
            ):
                self._state["phase"] = "done"
                # F5a: generation bloat metrics (LOC / new_deps / new_files)
                try:
                    from core.harness.execution.factory_bloat_metrics import write_bloat_metrics
                    _base = self._state.get("_bloat_baseline")
                    if not isinstance(_base, dict):
                        _base = None
                    write_bloat_metrics(self._state, baseline=_base)
                except Exception:
                    logging.getLogger(__name__).debug(
                        "write_bloat_metrics skipped", exc_info=True
                    )
                # Oversight: deterministic stage Mermaid (no LLM)
                try:
                    from core.harness.execution.run_structure_diagram import (
                        write_structure_diagram,
                    )
                    write_structure_diagram(
                        self._state,
                        stages=getattr(self._config, "stages", None),
                    )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "write_structure_diagram skipped", exc_info=True
                    )
                # Oversight P1: discardable evidence page (template + JSON)
                try:
                    from core.harness.execution.run_evidence_page import (
                        write_evidence_page,
                    )
                    write_evidence_page(
                        self._state,
                        stages=getattr(self._config, "stages", None),
                    )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "write_evidence_page skipped", exc_info=True
                    )
        except asyncio.CancelledError:
            self._state["phase"] = "failed"
            self._state["error_message"] = self._apply_operator_error(
                "Pipeline task cancelled"
            )
            raise
        except Exception as e:
            self._state["phase"] = "failed"
            raw_err = str(e)[:500]
            self._state["error_message"] = self._apply_operator_error(
                raw_err, protect=[raw_err]
            )
        finally:
            # Always attach structure diagram on terminal phases (done/failed)
            if self._state.get("phase") in ("done", "failed"):
                try:
                    from core.harness.execution.run_structure_diagram import (
                        write_structure_diagram,
                    )
                    if not isinstance(self._state.get("_structure_diagram"), dict):
                        write_structure_diagram(
                            self._state,
                            stages=getattr(self._config, "stages", None),
                        )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "write_structure_diagram terminal skipped", exc_info=True
                    )
                try:
                    from core.harness.execution.run_evidence_page import (
                        write_evidence_page,
                    )
                    if not isinstance(self._state.get("_evidence_page"), dict):
                        write_evidence_page(
                            self._state,
                            stages=getattr(self._config, "stages", None),
                        )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "write_evidence_page terminal skipped", exc_info=True
                    )
            if self._state.get("phase") not in ("done", "failed"):
                self._state["phase"] = "done"
                try:
                    from core.harness.execution.factory_bloat_metrics import write_bloat_metrics
                    write_bloat_metrics(
                        self._state,
                        baseline=self._state.get("_bloat_baseline")
                        if isinstance(self._state.get("_bloat_baseline"), dict)
                        else None,
                    )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "write_bloat_metrics in finally skipped", exc_info=True
                    )
                try:
                    from core.harness.execution.run_structure_diagram import (
                        write_structure_diagram,
                    )
                    write_structure_diagram(
                        self._state,
                        stages=getattr(self._config, "stages", None),
                    )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "write_structure_diagram in finally skipped", exc_info=True
                    )
                try:
                    from core.harness.execution.run_evidence_page import (
                        write_evidence_page,
                    )
                    write_evidence_page(
                        self._state,
                        stages=getattr(self._config, "stages", None),
                    )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "write_evidence_page in finally skipped", exc_info=True
                    )
            self._state["finished_at"] = __import__("datetime").datetime.now().isoformat()
            if self._persist_callback:
                self._persist_callback(dict(self._state))
            unregister_pipeline(project_id)

    async def _resume_from_hitl(self) -> None:
        """Recover after restart: re-register + enter HITL wait loop.
        The pipeline was paused at HITL when the server restarted.
        All state (including the completed stage's artifact) is intact.
        We just need to re-enter the Event-driven wait loop so the
        user can approve/reject and the pipeline can continue.
        """
        _log_engine = __import__("logging").getLogger("pipeline_engine")
        _log_engine.warning("v3.2 HITL recovery: resuming paused pipeline for project %s",
            self._state.get("project_id", "?"))
        idx = int(self._state.get("_current_stage_idx", 0) or 0)
        total = len(self._config.stages)
        # Defensive: if HITL fields were lost or point to a non-stage id (e.g. a
        # skill_name from an older broken recovery), re-derive from the current
        # stage index so the frontend still knows which stage/artifact to approve.
        _valid_stage_ids = {getattr(_s, 'id', '') for _s in self._config.stages}
        _hitl_id = self._state.get("_hitl_stage_id") or ""
        if (_hitl_id not in _valid_stage_ids) and 0 <= idx < total:
            _s = self._config.stages[idx]
            self._state["_hitl_stage_id"] = getattr(_s, 'id', '') or ''
            self._state["_hitl_phase_name"] = self._state.get("_hitl_phase_name") or (getattr(_s, 'hitl_phase', '') or 'review')
            self._state["_hitl_output_artifact"] = (
                str(getattr(_s, "output_artifact", "") or "").strip()
                or str(getattr(_s, "skill_name", "") or "").strip()
                or str(getattr(_s, "id", "") or "").strip()
            )
            _log_engine.warning("v3.2 HITL recovery: re-derived HITL fields from idx=%d (stage=%s)",
                                idx, getattr(_s, 'id', '?'))
        # Ensure phase is correct (may have been tampered by cleanup)
        self._state["phase"] = "paused"
        if self._persist_callback:
            self._persist_callback(dict(self._state))
        _log_engine.warning("v3.3 HITL recovery: waiting for approval at stage idx=%d", idx)
        await self._wait_for_hitl()
        # 为什么：force_terminate 也会 set resume_event；若不先看关机，会被当成「审批通过」
        # 推进下一阶段 → 用户第一次点强制重建像在续跑上一轮。
        if self._shutdown_requested or str(self._state.get("phase") or "") == "failed":
            _log_engine.warning(
                "v3.2 HITL recovery: shutdown/failed after wait — not advancing (idx=%d)",
                idx,
            )
            try:
                unregister_pipeline(self._state.get("project_id", ""))
            except Exception:
                pass  # noqa: cleanup-best-effort
            return
        # After wake: check if rejected or approved
        if self._reject_feedback:
            _log_engine.warning("v3.2 HITL recovery: rejected — invalidating from idx=%d", idx)
            self._invalidate_downstream(idx)
            self._state["_reject_feedback"] = self._reject_feedback
            # idx stays same — re-run current stage
        else:
            idx += 1  # Approved — move to next
            _log_engine.warning("v3.2 HITL recovery: approved — continuing from idx=%d", idx)
        # Continue with remaining stages（_run_stages_from 会在后续 HITL 处等待，禁止误标 done）
        self._state["phase"] = "executing"
        result = await self._run_stages_from(idx, self._state)
        if isinstance(result, dict):
            self._state = result
        if not self._shutdown_requested:
            _ph = str(self._state.get("phase") or "")
            # 为什么：下游再 HITL 暂停时绝不能写成 done+unregister，否则审批写入 DB 无人消费
            if _ph not in ("paused", "failed", "cancelled", "done"):
                self._state["phase"] = "done"
                _ph = "done"
            if _ph != "paused" and self._persist_callback:
                self._persist_callback(dict(self._state))
        # Unregister when done（仍 paused 则保持注册，由 _run_stages_from 内等待）
        if str(self._state.get("phase") or "") != "paused":
            try:
                unregister_pipeline(self._state.get("project_id", ""))
            except Exception:
                pass  # noqa: cleanup-best-effort
        elif not self._shutdown_requested:
            # _run_stages_from 应已在 HITL wait 内阻塞到结束；若仍 paused 说明异常返回
            _log_engine.warning(
                "v3.3 HITL recovery: still paused after _run_stages_from — keep registered"
            )


    async def _run_stages_from(self, start_idx: int, state: PipelineState) -> PipelineState:
        import asyncio
        state = dict(state)
        stages = self._config.stages
        session_id = state.get("session_id", "")
        # Config-driven pipeline mode: per-stage pipeline_mode or default "chain"
        _pipeline_mode = getattr(stages[0], "pipeline_mode", "chain") if stages else "chain"
        # MoA mode: Mixture of Agents — parallel references + aggregator synthesis
        if any(getattr(s, "routing_mode", "static") == "moa" for s in stages):
            return await self._run_moa(stages, state)
        # Swarm mode: multi-agent parallel competition (Skill 6, Octo Swarm)
        if any(getattr(s, "routing_mode", "static") == "swarm" for s in stages):
            return await self._run_swarm(stages, state)
        # Roundtable mode: multi-agent equal discussion (Skill 2, Octo Roundtable)
        if any(getattr(s, "routing_mode", "static") == "roundtable" for s in stages):
            return await self._run_roundtable(stages, state)
        # Debate mode: multi-agent adversarial collaboration (Skill 6)
        if any(getattr(s, "routing_mode", "static") == "debate" for s in stages):
            return await self._run_debate(stages, state)
        # Dynamic routing: LLM-driven stage selection (replaces static dependency layers)
        if self._should_use_dynamic_routing(stages, session_id):
            return await self._run_dynamic_routing(stages, state)
        # Compute dependency layers for parallel execution (P0-3)
        layers = self._compute_dependency_layers(stages, start_idx)
        # 为什么：用下标循环，HITL 批准/驳回后可重算 layers 并从 0 续跑
        _li = 0
        while _li < len(layers):
            layer = layers[_li]
            if not layer:
                _li += 1
                continue
            # Check cancel signal
            if _pipeline_cancels.get(state.get("session_id", "")):
                state["error"] = "cancelled_by_user"
                state["phase"] = PipelinePhase.FAILED
                state["_last_action_reason"] = "cancelled"
                _pipeline_cancels.pop(state.get("session_id", ""), None)
                break
            # Check if pipeline is already failed before executing layer
            if state.get("phase") == PipelinePhase.FAILED:
                state.setdefault("_last_action_reason", "phase_failed")
                # Fire-and-forget: trigger AutoLearner on pipeline failure
                try:
                    import asyncio as _asyncio_p
                    _asyncio_p.ensure_future(_trigger_pipeline_auto_learner(
                        agent_id=str(state.get("agent_id", "")),
                        run_id=str(state.get("_run_id", "")),
                        task=str(state.get("_pipeline_goal", "")),
                        error=str(state.get("error", "") or "pipeline phase failed"),
                        session_id=str(state.get("session_id", "")),
                    ))
                except Exception:
                    logging.getLogger(__name__).debug('_run_stages_from failed', exc_info=True)
                # Fire-and-forget: notify via messaging gateway on pipeline failure
                try:
                    import asyncio as _asyncio_gw
                    _asyncio_gw.ensure_future(_notify_pipeline_failure(state))
                except Exception:
                    logging.getLogger(__name__).debug('_run_stages_from failed', exc_info=True)
                break
            # Emit pre-layer state for frontend polling
            get_event_bus().emit(state.get("session_id", ""), "layer_before", {"state": dict(state)})

            # Apply propagation_rules — declarative cross-stage property forwarding
            for idx in layer:
                stage = stages[idx]
                rules = getattr(stage, "propagation_rules", None) or []
                for rule in rules:
                    try:
                        src_entity = rule.get("source_entity", "")
                        src_prop = rule.get("source_prop", "")
                        target_prop = rule.get("target_prop", "")
                        agg = rule.get("aggregation", "last")
                        # Look up source value from completed stages
                        for s in stages:
                            if s.id == src_entity and state.get(s.output_artifact):
                                val = state[s.output_artifact]
                                if agg == "concat" and target_prop in state:
                                    state[target_prop] = str(state.get(target_prop, "")) + str(val)
                                elif agg == "max":
                                    prev = state.get(target_prop, 0) or 0
                                    state[target_prop] = max(prev, val) if isinstance(val, (int, float)) else val
                                elif agg == "avg":
                                    cnt_key = f"_{target_prop}_cnt"
                                    cnt = (state.get(cnt_key, 0) or 0) + 1
                                    prev_sum = (state.get(target_prop, 0) or 0) * (cnt - 1)
                                    state[cnt_key] = cnt
                                    state[target_prop] = (prev_sum + val) / cnt
                                else:  # "last" or default
                                    state[target_prop] = val
                                break
                    except Exception as e:
                        logging.warning(str(e), exc_info=True)

            # Execute all stages in this layer sequentially
            results = []
            for i in layer:
                try:
                    result = await self._exec_single_stage(stages[i], i, state)
                    results.append(result)
                except Exception as e:
                    results.append(e)
            # Merge results and check for HITL
            paused = False
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    idx = layer[i]
                    import logging as _plog
                    _plog.getLogger("pipeline_engine").warning(
                        "Stage %d exception: %s", idx, result, exc_info=True)
                    state["_last_action_reason"] = f"stage_{idx}_error:{result}"
                    continue
                if result is None:
                    continue
                r_state, r_paused = result
                # Reducer-based state merge (config-driven, prevents parallel overwrite)
                self._merge_state(state, r_state, stages[layer[i]] if i < len(layer) else None)
                if r_paused:
                    paused = True
            # Handle conditional routing after layer results are merged
            route_to = state.pop("_route_after", None)
            if route_to is not None and isinstance(route_to, int) and 0 <= route_to < len(stages):
                # Re-compute layers from the routing target, skipping already-done stages
                layers = self._compute_dependency_layers(stages, route_to)
                _li = 0
                continue
            # Live state push for frontend polling
            get_event_bus().emit(state.get("session_id", ""), "layer_after", {"state": dict(state)})

            # P1-3: Dynamic budget redistribution — unused tokens distributed to remaining stages
            try:
                stage_count = len(stages)
                completed = sum(1 for s in stages if state.get(f"_stage_{s.id}_done"))
                remaining = stage_count - completed
                if remaining > 0:
                    total_budget = getattr(self._config, 'max_tokens_per_run', 100000)
                    try:
                        total_budget = int(total_budget) if not isinstance(total_budget, dict) else 100000
                    except (TypeError, ValueError):
                        total_budget = 100000
                    raw_used = state.get("tokens_used", 0)
                    try:
                        used = int(raw_used) if not isinstance(raw_used, dict) else int(
                            (raw_used or {}).get("total_tokens")
                            or (raw_used or {}).get("total")
                            or 0
                        )
                    except (TypeError, ValueError):
                        used = 0
                    expected_used = total_budget * (completed / stage_count)
                    if used < expected_used:
                        bonus = int((expected_used - used) // remaining)
                        current_bonus = int(state.get("_tokens_bonus", 0) or 0)
                        state["_tokens_bonus"] = current_bonus + bonus
            except Exception:
                logging.getLogger(__name__).debug('_stage_with_sem failed', exc_info=True)
            if paused:
                # 为什么：不得直接 return paused——recovery/approve_session 会误标 done 并卸注册，
                # 导致前端审批只写入 DB、引擎已不在等（HITL 审批后「跑一会儿又回来」）。
                _log_hitl = logging.getLogger("pipeline_engine")
                self._reject_feedback = ""
                state.pop("_reject_feedback", None)
                self._state = state
                if self._persist_callback:
                    self._persist_callback(dict(state))
                _log_hitl.warning(
                    "v3.3 _run_stages_from HITL wait: stage=%s idx=%s",
                    state.get("_hitl_stage_id"),
                    state.get("_current_stage_idx"),
                )
                _resumed = False
                while not self._shutdown_requested:
                    await self._wait_for_hitl()
                    if self._shutdown_requested:
                        break
                    if str(self._state.get("phase") or "") == "failed":
                        state = dict(self._state)
                        return state
                    state = dict(self._state)
                    _fb = (
                        self._reject_feedback
                        or str(state.get("_reject_feedback") or "")
                    ).strip()
                    if _fb:
                        paused_idx = int(state.get("_current_stage_idx", 0) or 0)
                        _log_hitl.warning(
                            "v3.3 _run_stages_from HITL reject: re-run idx=%d",
                            paused_idx,
                        )
                        self._invalidate_downstream(paused_idx)
                        state = dict(self._state)
                        state["_reject_feedback"] = _fb
                        self._reject_feedback = _fb
                        state["phase"] = "executing"
                        self._state = state
                        layers = self._compute_dependency_layers(stages, paused_idx)
                        _li = 0
                        _resumed = True
                        break
                    paused_idx = int(state.get("_current_stage_idx", 0) or 0)
                    nxt = paused_idx + 1
                    _log_hitl.warning(
                        "v3.3 _run_stages_from HITL approve: continue idx=%d",
                        nxt,
                    )
                    state["phase"] = "executing"
                    self._state = state
                    if nxt >= len(stages):
                        state["phase"] = PipelinePhase.DONE
                        self._state = state
                        layers = []
                        _li = 0
                        _resumed = True
                        break
                    layers = self._compute_dependency_layers(stages, nxt)
                    _li = 0
                    _resumed = True
                    break
                if self._shutdown_requested:
                    return state
                if _resumed:
                    continue
                return state
            _li += 1

        if state.get("phase") == PipelinePhase.EXECUTING:
            state["phase"] = PipelinePhase.DONE
        try:
            self._snapshot(state, "final_state")
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        # Crystallize successful pipeline execution into a reusable Skill
        try:
            await self._crystallize_skill(state)
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        # Feed execution into knowledge graph (F5: ops → knowledge auto-indexing)
        try:
            import asyncio
            asyncio.create_task(self._feed_execution_to_graph(state))
        except Exception:
            logging.getLogger(__name__).debug('_stage_with_sem failed', exc_info=True)
        # Notify PushManager on pipeline completion
        try:
            from core.harness.feedback_loops.push import get_push_manager
            pm = get_push_manager()
            if pm:
                pm.push("pipeline", payload={"type": "pipeline_complete", "phase": state.get("phase"),
                    "session_id": state.get("session_id")})
        except Exception:
            logging.getLogger("pipeline_engine").warning("best-effort skipped", exc_info=True)

        # Feed successful pipeline into CMM PatternAccumulator + ExperienceVector
        try:
            run_id = str(state.get("_run_id", ""))
            if run_id:
                from core.harness.memory.pattern_accumulator import get_pattern_accumulator
                pa = get_pattern_accumulator()
                await pa.extract_from_run(run_id=run_id, tenant_id=str(state.get("tenant_id", "")))

                # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
                from core.api.core_facade import get_experience_cache
                cache = get_experience_cache()
                agent_id = str(state.get("agent_id", ""))
                stage_count = len(state.get("stages", []))
                await cache.store(
                    run_id=run_id,
                    summary=f"[{agent_id}] Pipeline completed: {stage_count} stages",
                    label="success",
                )
        except Exception:
            logging.getLogger(__name__).debug('code failed', exc_info=True)

        # Generalize successful pipeline execution into reusable rules
        try:
            import asyncio as _asyncio_g
            _asyncio_g.ensure_future(_generalize_pipeline_success(state))
        except Exception:
            logging.getLogger(__name__).debug('code failed', exc_info=True)

        # Verify pipeline outputs against specifications (assertion/schema/regression checks)
        try:
            await _verify_pipeline_outputs(state)
        except Exception:
            logging.getLogger(__name__).debug('code failed', exc_info=True)
        # Update workflow_runs phase
        try:
            session_id = state.get("session_id", "")
            if session_id:
                _update_workflow_run_phase(session_id, state.get("phase", "done"))
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        # Clean up cancel registry entry (safety net, even if currently unused)
        sid = state.get("session_id", "")
        if sid:
            _pipeline_cancels.pop(sid, None)
        # Clean up intermediate artifacts to release memory after successful run
        try:
            self._cleanup_pipeline_artifacts(state)
        except Exception:
            logging.getLogger(__name__).debug('code failed', exc_info=True)
        if state.get("phase") != PipelinePhase.PAUSED:
            state["phase"] = PipelinePhase.DONE
        get_event_bus().emit(state.get("session_id", ""), "complete", {"state": dict(state)})
        return state


    async def _run_dynamic_routing(
        self, stages: List[PipelineStageConfig], state: PipelineState
    ) -> PipelineState:
        """LLM-driven routing loop — one stage at a time, Supervisor picks next."""
        from core.harness.execution.dynamic_router import DynamicRouter
        # Collect agent descriptions from stage configs
        agent_descriptions: Dict[str, str] = {}
        for s in stages:
            name = s.agent_name or s.agent_id
            if name:
                desc_parts = []
                if s.output_artifact:
                    desc_parts.append(f"output:{s.output_artifact}")
                if getattr(s, "uses_file_output", False):
                    desc_parts.append("file ops")
                agent_descriptions[name] = ", ".join(desc_parts) if desc_parts else "general"

        # Stage index map for routing
        stage_idx_map: Dict[str, int] = {s.id: i for i, s in enumerate(stages)}

        router = DynamicRouter(
            agent_descriptions=agent_descriptions,
            max_steps=int(os.getenv("AIPLAT_DYNAMIC_ROUTER_MAX_STEPS", "15")),
        )
        goal = state.get("_pipeline_goal", "execute pipeline")
        logger = logging.getLogger("pipeline_engine.dynamic_router")
        logger.info("Dynamic routing active: %d stages, goal='%s'",
                     len(stages), goal[:80])

        step = 0
        max_steps = router.max_steps
        done_indices: Set[int] = set()

        while step < max_steps:
            step += 1
            # Build list of not-yet-executed agents
            available_names = [
                s.agent_name or s.agent_id
                for i, s in enumerate(stages) if i not in done_indices
            ]
            if not available_names:
                break

            # Supervisor decides next agent
            available = available_names
            decision = await router._decide_next(state, goal, available, step)
            state.setdefault("_dynamic_trace", []).append({
                "step": step, "agent": decision.agent_name,
                "reasoning": decision.reasoning, "decision": decision.decision,
            })
            logger.info("DynamicRouter step %d: %s → %s",
                         step, decision.decision, decision.agent_name or "FINISH")

            if decision.decision != "call_agent" or not decision.agent_name:
                break  # FINISH or error

            # Find target stage index
            target_idx = None
            for i, s in enumerate(stages):
                if (s.agent_name == decision.agent_name or s.agent_id == decision.agent_name) and i not in done_indices:
                    target_idx = i
                    break

            if target_idx is None:
                logger.warning("Router chose agent '%s' but not found in remaining stages", decision.agent_name)
                continue

            # Execute single stage
            state["_last_action_reason"] = f"dynamic_routed_to:{decision.agent_name}"
            state["_current_stage_idx"] = target_idx
            get_event_bus().emit(state.get("session_id", ""), "layer_before", {"state": dict(state)})

            try:
                result = await asyncio.wait_for(
                    self._exec_single_stage(stages[target_idx], target_idx, state),
                    timeout=600,
                )
            except asyncio.TimeoutError:
                state["error"] = f"dynamic_stage_timeout:{decision.agent_name}"
                state["phase"] = PipelinePhase.FAILED
                break

            if isinstance(result, Exception):
                import logging as _plog2
                _plog2.getLogger("pipeline_engine").warning(
                    "Stage %d exception (dynamic): %s", target_idx, result, exc_info=True)
                state["_last_action_reason"] = f"stage_{target_idx}_error:{result}"
                continue
            if result is None:
                continue
            r_state, r_paused = result
            self._merge_state(state, r_state, stages[target_idx])
            done_indices.add(target_idx)

            if r_paused:
                state["phase"] = PipelinePhase.PAUSED
                return state

            if state.get("phase") == PipelinePhase.FAILED:
                break

            get_event_bus().emit(state.get("session_id", ""), "layer_after", {"state": dict(state)})

        logger.info("Dynamic routing finished: %d/%d stages executed", len(done_indices), len(stages))
        # Persist trace for developer visibility (3-tier Loop P2)
        await self._persist_dynamic_trace(state, done_indices, stages)
        return state


    def _compute_dependency_layers(
        self, stages: List[PipelineStageConfig], start_idx: int
    ) -> List[List[int]]:
        """Topologically sort stages into dependency layers for parallel execution."""
        artifact_to_idx: Dict[str, int] = {}
        node_id_to_idx: Dict[str, int] = {}
        for i, s in enumerate(stages):
            if s.output_artifact:
                artifact_to_idx[s.output_artifact] = i
            node_id_to_idx[s.id] = i

        import sys as _s, json as _j
        _s.stderr.write(f"### _COMPUTE_DEPS start={start_idx} stages={{{_j.dumps({i: s.id for i,s in enumerate(stages) if i>=start_idx})}}}\n")
        for i in range(start_idx, len(stages)):
            _s.stderr.write(f"  dep[{i}] {stages[i].id} output={stages[i].output_artifact} deps={stages[i].depends_on}\n")
        in_degree: Dict[int, int] = {}
        graph: Dict[int, List[int]] = {}
        for i in range(start_idx, len(stages)):
            graph[i] = []
            in_degree[i] = 0

        for i in range(start_idx, len(stages)):
            s = stages[i]
            deps = s.depends_on if s.depends_on else []
            if not deps and i > start_idx:
                # Default: depends on previous stage
                deps = [stages[i - 1].output_artifact] if stages[i - 1].output_artifact else []
            for dep in deps:
                dep_idx = node_id_to_idx.get(dep, artifact_to_idx.get(dep))
                if dep_idx is not None and dep_idx < i:
                    # Skip deps on stages before start_idx (already completed)
                    if dep_idx >= start_idx:
                        graph.setdefault(dep_idx, []).append(i)
                        in_degree[i] = in_degree.get(i, 0) + 1

        layers: List[List[int]] = []
        remaining = set(range(start_idx, len(stages)))
        while remaining:
            current = sorted([i for i in remaining if in_degree.get(i, 0) == 0])
            if not current:
                # Cycle or all remaining have unsatisfied deps; sequential fallback
                current = sorted(remaining)
                logging.getLogger("pipeline_engine").warning(
                    f"Pipeline dependency cycle detected among stages: {[stages[i].id for i in sorted(remaining)]}"
                )
            layers.append(current)
            for n in current:
                remaining.discard(n)
                for child in graph.get(n, []):
                    in_degree[child] = max(0, in_degree.get(child, 1) - 1)
            if current == sorted(remaining):
                remaining.clear()

        return layers

    # ── Phase 10: Dispatch tables (replace if/elif chains) ──


    def _emit_execution_decision(
        self,
        stage: PipelineStageConfig,
        state: PipelineState,
        *,
        path: str,
        execution_type: str = "",
        input_artifacts: Optional[List[str]] = None,
        confidence: Optional[float] = None,
        skill_name: str = "",
        handler_present: Optional[bool] = None,
        fail_closed_reason: str = "",
    ) -> None:
        """E3/v1.9: stamp ``state["_execution_decision"]`` + decision_trace path card."""
        try:
            from core.harness.execution.decision_trace import (
                build_execution_decision,
                record_decision as _record_decision,
            )
            _skill = str(skill_name or getattr(stage, "skill_name", "") or "")
            try:
                from core.schemas_builder import control_fuses_for_stage
                _max_steps = int(
                    getattr(self._config, "max_steps_per_stage", 10) if self._config else 10
                )
                _control = control_fuses_for_stage(stage, max_steps=_max_steps)
            except Exception:
                _control = {}
            _ex = build_execution_decision(
                architecture_profile=str(getattr(stage, "architecture_profile", "") or ""),
                execution_backend=str(getattr(stage, "execution_backend", "") or ""),
                agent_type=str(getattr(stage, "agent_type", "") or ""),
                capability_profile=str(
                    state.get("_capability_profile")
                    or getattr(stage, "capability_profile", "")
                    or ""
                ),
                execution_type=execution_type,
                path=path,
                upgrade_policy=str(getattr(stage, "upgrade_policy", "") or ""),
                downgrade_reason=str(state.get("_capability_downgrade_reason") or ""),
                demote_skipped=str(state.get("_capability_demote_skipped") or ""),
                stage_id=str(getattr(stage, "id", "") or ""),
                skill_name=_skill,
                handler_present=handler_present,
                fail_closed_reason=fail_closed_reason,
                control=_control,
            )
            state["_execution_decision"] = _ex
            _prog = state.get("_progress")
            if isinstance(_prog, dict):
                _prog["execution_decision"] = _ex
            _run_id = (
                state.get("project_id")
                or state.get("session_id")
                or state.get("_run_id", "")
            )
            if not _run_id:
                return
            _depends_on: List[str] = []
            for _s in self._config.stages if self._config else []:
                if getattr(_s, "output_artifact", "") in (input_artifacts or []):
                    _depends_on.append(getattr(_s, "id", ""))
            _record_decision(
                str(_run_id),
                stage.id,
                depends_on=_depends_on,
                confidence=confidence,
                agent_id=getattr(stage, "agent_id", "") or "",
                execution=_ex,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "execution decision emit skipped", exc_info=True
            )
    # stage skill / chained / deploy → PipelineSkillRunnerMixin (Phase 2)

    async def _apply_review_gate(self, stage: PipelineStageConfig, state: PipelineState) -> PipelineState:
        """Apply post-stage review based on declarative review_gate field."""
        gate = getattr(stage, 'review_gate', 'quick') or 'quick'
        _dv = getattr(stage, "done_verify", None)
        _hard_review = isinstance(_dv, dict) and bool(_dv.get("require_review"))
        # Soft review_gate=none skips; hard require_review still needs a receipt check.
        if _hard_review and (
            state.get("_require_review_incomplete")
            or str(state.get("_done_verify_last_reason") or "").startswith("done_verify:")
        ):
            reason = str(
                state.get("_done_verify_last_reason")
                or state.get("error")
                or "require_review incomplete"
            ).strip()
            state["phase"] = PipelinePhase.FAILED
            state["error"] = reason
            state["_last_action_reason"] = "require_review_incomplete"
            key = stage.output_artifact or stage.id
            art = state.get(key)
            if isinstance(art, dict):
                art = dict(art)
                art["status"] = "failed"
                art["error"] = reason
                art["done_verify_veto"] = reason
                state[key] = art
            return state
        if gate == "none" and not _hard_review:
            return state
        if gate == "none" and _hard_review:
            gate = "quick"
        if gate == "quick":
            # Skip quick review for flow nodes (start/end) and human input
            nt = getattr(stage, 'node_type', None) or ''
            if nt in ('start', 'end', 'human'):
                return state
            artifact = state.get(stage.output_artifact)
            issues = self._quick_validate(artifact, stage)
            # For code-generating stages: additional py_compile check
            if stage.uses_file_output and isinstance(artifact, dict):
                compile_issues = self._validate_stage_code(artifact)
                issues.extend(compile_issues)
            if issues:
                state["_quick_check_issues"] = issues
                state["phase"] = PipelinePhase.FAILED
                state["error"] = f"quick_review_failed: {len(issues)} issues"
                state["_last_action_reason"] = "quick_review_failed"
        elif gate == "llm":
            try:
                files_summary = ""
                if stage.uses_file_output and isinstance(state.get(stage.output_artifact), dict):
                    collected = self._collect_files(state[stage.output_artifact])
                    files_summary = "\n".join(f"- {f['path']} ({len(f.get('content',''))} bytes)" for f in collected[:20])
                prompt = (
                    f"## Code Review\n"
                    f"Review the stage output below for the following categories. "
                    f"Respond ONLY with valid JSON.\n\n"
                    f"### Categories (each scored 0-10):\n"
                    f"- security: any hardcoded secrets, injection risks, missing auth checks\n"
                    f"- correctness: logic errors, import resolution, type consistency\n"
                    f"- style: naming conventions, code duplication, dead code\n"
                    f"- completeness: all required files present, no placeholder stubs\n"
                    f"- testability: assertable behavior, edge case coverage\n\n"
                    f"### Stage: {stage.agent_id or stage.id}\n"
                    f"### Files:\n{files_summary}\n\n"
                    f"### Output (first 3000 chars):\n"
                    f"{json.dumps(state.get(stage.output_artifact, {}), default=str)[:3000]}\n\n"
                    f'Reply JSON ONLY: {{"verdict":"PASS|FAIL","scores":{{"security":0,"correctness":0,"style":0,"completeness":0,"testability":0}},"issues":[],"suggestion":""}}'
                )
                result = await self._eval_runner.run(prompt, state)
                content = getattr(result, 'content', '') if hasattr(result, 'content') else str(result)
                try:
                    json_match = re.search(r'\{.*"verdict".*\}', content.replace('\n', ' '), re.DOTALL)
                    review = json.loads(json_match.group(0)) if json_match else {}
                except (json.JSONDecodeError, AttributeError):
                    review = {}
                if isinstance(review, dict) and review.get("verdict", "").upper() == "PASS":
                    state["_last_review"] = review  # store for traceability
                else:
                    state["phase"] = PipelinePhase.FAILED
                    state["error"] = f"llm_review_rejected: {review.get('suggestion', content[:200])}"
                    state["_last_action_reason"] = "llm_review_rejected"
                    state["_last_review"] = review
            except Exception:
                logging.getLogger("pipeline_engine").debug("best-effort skipped", exc_info=True)
        elif gate == "hitl":
            state["phase"] = PipelinePhase.PAUSED
            state["_hitl_phase_name"] = getattr(stage, 'hitl_phase', '') or 'review'
            # v2.9: enable GrillingBridge for HITL stages
            state["_hitl_grilling_available"] = True
            from core.harness.knowledge.domain_router import get_domain_router
            state["_hitl_domain_id"] = state.get("domain_id") or get_domain_router().default_kb_domain()
            state["_hitl_output_artifact"] = (
                str(getattr(stage, "output_artifact", "") or "").strip()
                or str(getattr(stage, "skill_name", "") or "").strip()
                or str(getattr(stage, "id", "") or "").strip()
            )
            try:
                from core.harness.execution.factory_hitl_prereview import (
                    attach_hitl_prereview,
                )

                _cfg = getattr(self, "_config", None)
                attach_hitl_prereview(
                    state,
                    stage=stage,
                    stages=getattr(_cfg, "stages", None) if _cfg else None,
                )
            except Exception:
                logging.getLogger("pipeline_engine").debug(
                    "hitl prereview attach skipped", exc_info=True
                )
            self._audit_hitl(state, "hitl_paused", detail=f"gate:{state['_hitl_phase_name']}")
        return state


    async def _exec_single_stage(
        self, stage: PipelineStageConfig, idx: int, state: PipelineState
    ) -> Optional[Tuple[PipelineState, bool]]:
        """Execute a single pipeline stage. Returns (updated_state, is_paused)."""
        import copy
        local_state = dict(state)
        artifact = None  # Prevent UnboundLocalError in edge cases
        try:
            from core.harness.execution.contrast_signals import clear_contrast_signals
            clear_contrast_signals(local_state)
        except Exception:
            logging.debug("stage contrast clear skipped", exc_info=True)
        local_state["_current_stage_idx"] = idx
        graph_trace: List[Dict] = []
        local_state.setdefault("_graph_trace", [])
        local_state["_graph_trace"] = list(local_state["_graph_trace"])  # shallow copy for parallel safety
        local_state["_shared_state_board"] = list(local_state.get("_shared_state_board", []))  # same for board

        # Compute input hash for incremental execution
        # Uses configured input_hash_keys or falls back to all upstream state keys
        input_hash_keys = getattr(stage, 'input_hash_keys', []) or (
            [s.output_artifact for s in self._config.stages[:idx]
             if s.output_artifact and local_state.get(s.output_artifact)]
            if idx > 0 else []
        )
        if input_hash_keys:
            import hashlib, json as _jhash
            input_snapshot = {k: str(local_state.get(k, ""))[:500] for k in input_hash_keys}
            current_hash = hashlib.sha256(
                _jhash.dumps(input_snapshot, sort_keys=True).encode()
            ).hexdigest()[:16]
            stored_hash = local_state.get(f"_input_hash_{stage.id}", "")
            if stored_hash and stored_hash != current_hash:
                # Inputs changed — force re-execution even if output exists
                local_state.pop(stage.output_artifact, None)
            local_state[f"_input_hash_{stage.id}"] = current_hash

            # Result cache: reuse output if same (stage_id, input_hash) seen before
            cache_key = f"_cache_{stage.id}_{current_hash}"
            cached = local_state.get(cache_key)
            if cached and not local_state.get(stage.output_artifact):
                # Restore cached output from previous run with identical inputs
                local_state[stage.output_artifact] = cached
                local_state["_last_action_reason"] = f"cache_hit:{stage.id}"

        # Skip if already done (but not for empty/error artifacts)
        existing = local_state.get(stage.output_artifact)
        # Don't skip if the existing artifact is an error state
        is_error_state = isinstance(existing, dict) and existing.get("loop_state") == "error"
        if (
            existing
            and not is_error_state
            and PipelineEngine._is_reusable_stage_artifact(existing)
            and not (stage.retry_target_id and not self._check_done(stage, local_state))
        ):
                graph_trace.append({"node": stage.id, "status": "skipped", "reason": f"{stage.output_artifact}_exists", "ts": time.time()})
                local_state[f"_stage_{stage.id}_done"] = True
                local_state["_last_action_reason"] = f"skip:{stage.output_artifact}_exists"
                # Capture per-stage reflection for self-improvement loop
                from core.harness.execution.stage_reflection import stage_reflection_due
                if stage_reflection_due(stage, local_state):
                    try:
                        reflection = await self._capture_stage_reflection(stage, local_state)
                        if reflection:
                            local_state[f"_reflection_{stage.id}"] = reflection
                    except Exception as e:
                        logging.warning(str(e), exc_info=True)
                return local_state, False

        t_start = time.time()
        graph_trace.append({"node": stage.id, "status": "started", "ts": t_start})
        local_state["_graph_trace"] = graph_trace
        local_state[f"_stage_ts_{stage.id}"] = t_start
        get_event_bus().emit(local_state.get("session_id", ""), "node_started", {"state": dict(local_state), "node_id": stage.id})

        # Ontology guard: validate stage against ontology constraints before execution
        if getattr(stage, 'ontology_class', ''):
            from core.harness.infrastructure.gates.policy_gate import check_stage_ontology_guard
            guard_violation = await check_stage_ontology_guard(stage, local_state)
            if guard_violation:
                local_state["error"] = guard_violation
                local_state[f"_stage_{stage.id}_done"] = True
                local_state["_last_action_reason"] = f"ontology_guard_blocked:{stage.id}"
                logging.getLogger("pipeline_engine").warning(
                    "Ontology guard blocked stage %s: %s", stage.id, guard_violation[:200],
                )
                return local_state, False

        # Phase 10: declarative execution via dispatch table (replaces old if/elif chain)
        local_state = await self._dispatch_execute(stage, local_state)
        constraint_retries = 0
        max_constraint_retries = int(os.getenv("AIPLAT_MAX_CONSTRAINT_RETRIES", "3"))
        # 为什么：二次 dispatch 必须在 while 内；原先缩进在 while 外 → 每阶段无条件再跑一遍
        # （测真 handler 已出报告后仍卡住「执行中」，UI 长时间不结束）。
        while local_state.get("_constraint_retry_pending") and constraint_retries < max_constraint_retries:
            local_state.pop("_constraint_retry_pending", None)
            local_state["error"] = ""
            constraint_retries += 1
            local_state["_constraint_retry_count"] = constraint_retries
            local_state = await self._dispatch_execute(stage, local_state)
        if local_state.get("_constraint_retry_pending"):
            # 与 run() 一致：打回次数用尽仍未收敛 → fail-closed，禁止空产物放行
            local_state.pop("_constraint_retry_pending", None)
            local_state["phase"] = PipelinePhase.FAILED
            local_state["error"] = (
                str(local_state.get("error") or "").strip()
                or "constraint_retry_exhausted"
            )
            local_state["_last_action_reason"] = "constraint_retry_exhausted"
        t_end = time.time()
        local_state[f"_stage_{stage.id}_done"] = True
        # Evaluate stage health from scoring_dimensions (heuristic, zero-LLM-cost)
        await self._evaluate_stage_health(stage, local_state)
        # Cache result for future runs with identical inputs
        input_hash = local_state.get(f"_input_hash_{stage.id}", "")
        if input_hash and local_state.get(stage.output_artifact) is not None:
            local_state[f"_cache_{stage.id}_{input_hash}"] = local_state[stage.output_artifact]
        artifact = local_state.get(stage.output_artifact)
        # Structured state board milestone — only key facts, no raw reasoning
        try:
            board = local_state.setdefault("_shared_state_board", [])
            if not local_state.get("error"):
                summary_keys: List[str] = []
                if isinstance(artifact, dict):
                    _artifact_keys = list(artifact.keys())
                    summary_keys = [k for k in _artifact_keys if k not in ("raw_output", "_compare", "code_graph")][:5]
                board.append({
                    "stage_id": stage.id,
                    "agent_id": stage.agent_id,
                    "ts": t_end,
                    "done": True,
                    "output_preview": str(artifact)[:300] if artifact is not None else "(empty)",
                    "output_keys": summary_keys,
                })
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        if artifact is not None:
            local_state[f"_stage_output_{stage.id}"] = json.dumps(artifact, ensure_ascii=False)[:2000]
        # Stage product-quality review (Skill/Agent/Tool rules, PRD-gated per output).
        # Hard coding failures flip the stage — do not leave green with fail QR only.
        try:
            from core.management.execution_quality_review import (
                review_pipeline_stage,
                quality_review_blocks_success,
            )
            _st = "failed" if local_state.get("error") or local_state.get(f"_stage_failed_id") == stage.id else "completed"
            _qr = review_pipeline_stage(
                stage=stage,
                artifact=artifact if artifact is not None else local_state.get(stage.output_artifact),
                input_payload=local_state.get(f"_stage_input_{stage.id}"),
                status=_st,
            )
            if isinstance(_qr, dict):
                local_state[f"_quality_review_{stage.id}"] = _qr
                if _st == "completed" and quality_review_blocks_success(_qr):
                    _qr_err = str(
                        (_qr.get("headline") if isinstance(_qr, dict) else None)
                        or "stage product failed quality review"
                    )[:500]
                    local_state["error"] = _qr_err
                    local_state[f"_stage_failed_id"] = stage.id
                    local_state["_require_review_incomplete"] = True
                    local_state["phase"] = PipelinePhase.FAILED
                    local_state["_last_action_reason"] = "quality_review_blocked"
                    logging.getLogger("pipeline_engine").warning(
                        "stage quality_review blocked success: stage=%s verdict=%s",
                        stage.id,
                        _qr.get("verdict"),
                    )
        except Exception as e:
            logging.debug("pipeline stage quality_review skipped: %s", e, exc_info=True)
            _dv_st = getattr(stage, "done_verify", None)
            if not isinstance(_dv_st, dict):
                _dv_st = {}
            _rg_st = str(getattr(stage, "review_gate", "") or "").strip().lower()
            _qr_hard = (
                bool(getattr(stage, "uses_file_output", False))
                or bool(getattr(stage, "refactor_sop", False))
                or bool(_dv_st.get("require_review"))
                or bool(local_state.get("_coding_veto_exhausted"))
                or bool(local_state.get("_require_review_incomplete"))
                or _rg_st not in ("", "none", "off", "false", "0")
            )
            if (
                _qr_hard
                and not local_state.get("error")
                and local_state.get("phase") != PipelinePhase.FAILED
            ):
                local_state["error"] = (
                    "stage quality_review failed "
                    "(exception; fail-closed for coding/review)"
                )
                local_state[f"_stage_failed_id"] = stage.id
                local_state["_require_review_incomplete"] = True
                local_state["phase"] = PipelinePhase.FAILED
                local_state["_last_action_reason"] = "quality_review_exception"
        elapsed = round(t_end - local_state.get(f"_stage_ts_{stage.id}", t_end), 1)
        local_state[f"_stage_elapsed_{stage.id}"] = elapsed
        get_event_bus().emit(local_state.get("session_id", ""), "node_ended", {"state": dict(local_state), "node_id": stage.id, "elapsed": elapsed})
        # Capture reflection after fresh execution too (not just on skip/re-run)
        from core.harness.execution.stage_reflection import stage_reflection_due
        if stage_reflection_due(stage, local_state):
            try:
                reflection = await self._capture_stage_reflection(stage, local_state)
                if reflection:
                    local_state[f"_reflection_{stage.id}"] = reflection
            except Exception as e:
                logging.warning(str(e), exc_info=True)
        # Auto-initialize task_list if stage output contains trackable sub-items
        artifact = local_state.get(stage.output_artifact)
        if isinstance(artifact, dict) and not local_state.get("task_list"):
            for sub_key in ("items", "tasks", "functional_requirements"):
                if isinstance(artifact.get(sub_key), list):
                    self._init_task_list(local_state, artifact)
                    break
        # Quick rule-based validation — lightweight Outcome Checker
        quick_check = self._quick_validate(artifact, stage)
        if quick_check:
            local_state.setdefault("_quick_check_issues", []).extend(quick_check)
        # Behavioral verification: py_compile for code, JSON schema for non-code
        try:
            bv = self._verify_stage_behavior(stage, artifact, output_dir=local_state.get("output_dir", ""))
            local_state[f"_behavior_verify_{stage.id}"] = bv
            if not bv.get("verified", True):
                local_state.setdefault("_quick_check_issues", []).append(
                    f"behavior_verify_failed: {bv.get('checks', [])}"
                )
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        cfg_fields = getattr(stage, 'coverage_trace_fields', None) or {}
        comp_key = cfg_fields.get("components_key", "components")
        files_key = cfg_fields.get("files_key", "files")
        tests_key = cfg_fields.get("test_cases_key", "test_cases")
        _trace_status = "completed"
        _trace_force = str(local_state.get("_force_failed_status") or "").strip().lower()
        if (
            local_state.get("phase") == PipelinePhase.FAILED
            or local_state.get("_finalize_hard_fail")
            or local_state.get("_require_review_incomplete")
            or bool(_trace_force)
            or str(local_state.get("error") or "").startswith("done_verify:")
            or (
                isinstance(artifact, dict)
                and str(artifact.get("status") or "") == "failed"
            )
        ):
            _trace_status = "timeout" if _trace_force == "timeout" else "failed"
        graph_trace.append({"node": stage.id, "status": _trace_status, "ts": time.time(), "metrics": {
            "artifact_fields": list(artifact.keys())[:5] if isinstance(artifact, dict) else [],
            "components_count": len(artifact.get(comp_key, [])) if isinstance(artifact, dict) else 0,
            "files_count": len(artifact.get(files_key, [])) if isinstance(artifact, dict) else 0,
            "test_cases_count": len(artifact.get(tests_key, [])) if isinstance(artifact, dict) else 0,
        }})

        if local_state.get("phase") == PipelinePhase.FAILED:
            graph_trace.append({"node": stage.id, "status": "failed", "reason": "phase_failed", "ts": time.time()})
            # Write pt_ snapshot for SystemDiagnostician (B)
            try:
                from core.harness.ontology_engine.graph_index import GraphIndex
                from core.harness.knowledge.context_bus import _resolve_graph_tenant
                import json as _json_pt
                # 为什么：N09 K30 — pipeline 阶段快照写租户原子图
                from core.harness.knowledge.domain_router import get_domain_router
                kg = GraphIndex.load(get_domain_router().knowledge_atom_domain(), tenant_id=_resolve_graph_tenant())
                pt_id = f"pt_{stage.id}_{int(time.time())}"
                kg.add_entity(pt_id, _json_pt.dumps({
                    "stage": str(stage.id), "status": "failed",
                }, ensure_ascii=False)[:500], "SystemSnapshot", source_doc_id=str(int(time.time())))
            except Exception:
                logging.getLogger(__name__).debug('code failed', exc_info=True)
            return local_state, True

        # Phase 10: declarative review gate (replaces old hitl/hitl_after_execute if/elif)
        local_state = await self._apply_review_gate(stage, local_state)
        if local_state.get("phase") == PipelinePhase.FAILED:
            graph_trace.append({"node": stage.id, "status": "failed", "reason": "review_gate_failed", "ts": time.time()})
            return local_state, True
        if local_state.get("phase") == PipelinePhase.PAUSED:
            self._snapshot(local_state, f"stage_{stage.id}_done")
            return local_state, True

        # Git auto-commit on stage completion
        self._git_commit_stage(stage, local_state)

        # Phase C: independent assessment agent (AssessAgent — scores, never fixes)
        expected_outcomes = getattr(stage, 'expected_outcomes', None) or []
        rubric_path = getattr(stage, 'rubric_path', '') or ''
        if expected_outcomes or rubric_path:
            await self._assess_stage_output(stage, local_state)

        # Ontology: auto-register artifact as knowledge entity
        if getattr(stage, 'ontology_class', '') and not local_state.get("error"):
            await self._register_artifact_to_ontology(stage, local_state)

        # Quality signal: record pipeline assessment for ontology entities
        if getattr(stage, 'ontology_class', ''):
            await self._record_quality_signal_for_stage(stage, local_state)

        # Fine-grained stage reward computation
        self._compute_stage_reward(stage, local_state)

        # Conditional routing: evaluate routing_rules, record target if triggered
        route_to = self._evaluate_routing(stage, local_state)
        if route_to is not None:
            local_state["_route_after"] = route_to
            local_state["_last_action_reason"] = f"routed_to:{self._config.stages[route_to].id}"

        return local_state, False

