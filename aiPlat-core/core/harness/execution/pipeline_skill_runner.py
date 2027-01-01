"""Pipeline skill execution helpers（从 pipeline_engine 迁出，Phase 2）。

职责：stage skill 执行、chained skill、artifact 落盘与结果部署。
非目标：stage 拓扑调度、eval/prompt/healing、run 主循环。
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, TYPE_CHECKING

from core.harness.execution.phase import PipelinePhase
from core.harness.execution.pipeline_deploy_paths import (
    resolve_agent_app_deploy_path as _resolve_agent_app_deploy_path,
    write_deploy_file,
)
from core.harness.execution.pipeline_eval import _apply_skip_pytest_gate
from core.schemas_builder import PipelineStageConfig
from core.utils.paths import get_aiplat_data_dir, get_aiplat_home

if TYPE_CHECKING:
    from core.harness.execution.pipeline_engine import PipelineState
else:
    # Runtime: annotations are strings (future); keep name for older introspection.
    PipelineState = Dict[str, Any]  # type: ignore[misc, assignment]


def format_generation_contract_feedback(
    blocking: Sequence[Any],
    *,
    attempt: int = 1,
    max_attempts: int = 1,
) -> str:
    """把 admit/契约 blocking 编成同阶段打回反馈（非 L0/L1 人审意见）。

    Args:
        blocking: ``contract_blocking`` 条目（如 ``bom_product_mismatch:name``）。
        attempt: 当前打回序号（1-based）。
        max_attempts: 配置的最大打回次数。

    Returns:
        以 ``GENERATION_CONTRACT:`` 开头的反馈正文，供 ``_reject_feedback`` 注入。
    """
    items: List[str] = []
    for x in blocking or []:
        s = str(x or "").strip()
        if s:
            items.append(s)
    body = "; ".join(items[:16]) if items else "capability_bom vs ## FILE: product mismatch"
    return (
        f"GENERATION_CONTRACT: attempt {attempt}/{max_attempts}. "
        f"BOM create/bind names must match ## FILE: stems exactly (no near-synonym invent). "
        f"Missing or drifted: {body}. "
        "Re-emit the full agent_app with every BOM item covered by a same-named FILE."
    )


class PipelineSkillRunnerMixin:
    """PipelineEngine mixin：skill 执行与结果部署。"""

    async def _run_stage_skill(self, stage: PipelineStageConfig, state: PipelineState) -> PipelineState:
        """Execute a stage via its configured skill, loading SOP from SKILL.md.

        The engine knows NOTHING about what the skill does — it just:
        1. Resolves skill name from stage config
        2. Loads the skill's SOP (system prompt) from SKILL.md
        3. Calls LLM with the SOP + full pipeline state as context
        4. Optionally runs pytest for test-generating skills
        5. Stores result under stage.output_artifact
        """
        _skill_name = getattr(stage, 'skill_name', '') or ''
        if not _skill_name:
            return state

        # ── L2: skip_pytest_gate — generic gate on test-execution stages ──
        # Config-driven: stages declare test_execution_mode="pytest" (team YAML/AGENT.md);
        # 落盘收敛到共享 _apply_skip_pytest_gate（P1-7，防与 _exec_test_runner 双份漂移）。
        if (state.get("skip_pytest_gate")
                and getattr(stage, 'test_execution_mode', '') == "pytest"):
            _skip_key = getattr(stage, 'test_result_key', '') or getattr(stage, 'output_artifact', '') or _skill_name
            if _apply_skip_pytest_gate(state, _skip_key):
                state["_progress"] = {"stage": _skill_name, "status": "completed",
                                      "elapsed_sec": 0, "backend": "skipped_gate", "current_step": 0}
                logging.getLogger("pipeline_engine").warning(
                    "Skill %s: pytest gate skipped (skip_pytest_gate=true)", _skill_name)
                return state

        # P1 generation_protocol：上游指纹未变且已有产出 → 跳过 LLM
        try:
            from core.harness.execution.generation_protocol import try_fingerprint_skip

            if try_fingerprint_skip(state, stage):
                state["_progress"] = {
                    "stage": getattr(stage, "output_artifact", "") or _skill_name,
                    "status": "completed",
                    "elapsed_sec": 0,
                    "backend": "fingerprint_skip",
                    "current_step": 0,
                }
                logging.getLogger("pipeline_engine").info(
                    "Skill %s: fingerprint_skip (inputs unchanged)", _skill_name
                )
                if self._persist_callback:
                    self._persist_callback(dict(state))
                return state
        except Exception:
            logging.getLogger(__name__).debug(
                "try_fingerprint_skip precheck failed", exc_info=True
            )

        import os as _os, logging as _log
        import time as _time
        _t0 = _time.time()

        # ── Write running progress immediately — frontend poll sees current stage ──
        _stage_tag = getattr(stage, 'output_artifact', '') or _skill_name
        state["_progress"] = {
            "stage": _stage_tag,
            "status": "running",
            "started_at": _t0,
            "backend": "llm",
            "current_step": 0,
        }
        if self._persist_callback:
            self._persist_callback(dict(state))

        # Step-level metadata (populated by domain/context injection + quality bus)
        _domain_id = ""
        _context_enriched = False
        _quality_score = 0.0
        _profile = getattr(stage, 'context_profile', 'code') or 'code'

        # ── 1. Resolve SOP from SKILL.md ──
        _sop_body = ""
        _execution_type = ""
        _here = _os.path.dirname(_os.path.abspath(__file__))
        _sp = _os.path.join(_here, "..", "..", "engine", "skills", _skill_name, "SKILL.md")
        _sp = _os.path.abspath(_sp)
        _alt = get_aiplat_data_dir(f"skills/{_skill_name}/SKILL.md")
        if not _os.path.isfile(_sp):
            _sp = _alt
        if _os.path.isfile(_sp):
            with open(_sp, "r") as _sf:
                _raw = _sf.read()
            if _raw.startswith("---"):
                _parts = _raw.split("---", 2)
                _sop_body = _parts[2].strip() if len(_parts) > 2 else ""
                try:
                    import yaml as _yaml_mod
                    _fm = _yaml_mod.safe_load(_parts[1])
                    if isinstance(_fm, dict):
                        _execution_type = str(_fm.get("execution_type", "") or "").strip()
                except Exception:
                    _execution_type = ""
        if not _sop_body:
            _log.getLogger("pipeline_engine").warning(
                "Skill %s: no SOP found, falling back to ReAct", _skill_name)
            return state  # caller falls through to _exec_stage

        def _stage_skill_failed(err: str, backend: str) -> "PipelineState":
            """Skill 硬失败：写入产物，并按 failure_strategy 停机（默认 fail_pipeline）。

            为什么：早退若只写 artifact 不改 phase，event-driven run() 会 idx+=1，
            跳过 architect HITL 直接进编程——SIDE_EFFECT 误杀时尤其致命。
            """
            _artifact_key = getattr(stage, "output_artifact", "") or _skill_name
            if _artifact_key:
                state[_artifact_key] = {
                    "raw_output": err,
                    "elapsed_sec": round(_time.time() - _t0, 2),
                    "status": "failed",
                    "error": err,
                }
            state["_progress"] = {
                "stage": _skill_name,
                "status": "failed",
                "elapsed_sec": round(_time.time() - _t0, 2),
                "backend": backend,
                "current_step": 0,
            }
            _fc = err if backend == "execution_type" else ""
            try:
                _hp_fail = _os.path.isfile(
                    _os.path.join(_os.path.dirname(_sp), "handler.py")
                ) if _sp else False
                self._emit_execution_decision(
                    stage,
                    state,
                    path="",
                    execution_type=_execution_type,
                    skill_name=_skill_name,
                    handler_present=_hp_fail,
                    fail_closed_reason=_fc,
                    confidence=0.0,
                )
            except Exception:
                _log.getLogger("pipeline_engine").debug(
                    "fail path-card emit skipped", exc_info=True
                )
            # 为什么：默认 fail_pipeline；skip_stage 才允许继续（仍无 HITL，因未产出可审稿）
            _fs = str(
                getattr(stage, "failure_strategy", "fail_pipeline") or "fail_pipeline"
            ).strip().lower()
            if _fs != "skip_stage":
                state["phase"] = PipelinePhase.FAILED
                state["error"] = err
                state["_last_action_reason"] = f"skill_failed:{backend}"
            if self._persist_callback:
                self._persist_callback(dict(state))
            return state

        # Explicit execution_type: coerce aliases; unknown → production hard-fail
        if _execution_type:
            try:
                from core.harness.registry.execution_type_policy import (
                    coerce_execution_type,
                    execution_type_fail_closed as _et_fail_closed,
                )

                _coerced_et, _et_err = coerce_execution_type(
                    _execution_type, skill_name=_skill_name
                )
                if _et_err:
                    return _stage_skill_failed(_et_err, "execution_type")
                _execution_type = str(_coerced_et or "")
            except Exception as _et_exc:
                _et_fc = False
                try:
                    from core.harness.registry.execution_type_policy import (
                        execution_type_fail_closed as _et_fail_closed,
                    )

                    _et_fc = bool(_et_fail_closed())
                except Exception:
                    _log.getLogger("pipeline_engine").debug(
                        "execution_type_fail_closed probe failed", exc_info=True
                    )
                if _et_fc:
                    return _stage_skill_failed(
                        f"Skill '{_skill_name}': execution_type coerce failed: {_et_exc}",
                        "execution_type",
                    )
                _log.getLogger("pipeline_engine").debug(
                    "execution_type coerce skipped", exc_info=True
                )

        # ── 1.5. Handler execution (execution_type: handler/hybrid — no LLM fallback) ──
        # Runs BEFORE execution_backend llm/agent split — handler is never bypassed by oneshot LLM.
        if _execution_type in ("handler", "hybrid"):
            _handler_path = _os.path.join(_os.path.dirname(_sp), "handler.py")
            if _os.path.isfile(_handler_path):
                try:
                    import importlib.util as _iu
                    _spec = _iu.spec_from_file_location(f"skill_handler_{_skill_name}", _handler_path)
                    if _spec and _spec.loader:
                        _hmod = _iu.module_from_spec(_spec)
                        _spec.loader.exec_module(_hmod)
                        if hasattr(_hmod, "execute") and callable(_hmod.execute):
                            # 测执入口：先按题意写回 invoke.skill，再构造 handler params
                            _gate_pre = getattr(stage, "quality_gate", None) or {}
                            if isinstance(_gate_pre, dict) and _gate_pre.get(
                                "finalize_upstream_test_cases"
                            ):
                                try:
                                    from core.harness.execution.factory_artifact_sanitize import (
                                        finalize_upstream_test_cases_invoke_gate,
                                    )

                                    finalize_upstream_test_cases_invoke_gate(
                                        state, stage=stage
                                    )
                                except Exception:
                                    logging.getLogger(__name__).debug(
                                        "pre-handler invoke realign skipped",
                                        exc_info=True,
                                    )
                            _hparams = self._build_handler_params(stage, state)
                            _hres = _hmod.execute(_hparams)
                            import asyncio as _aio_mod
                            if _aio_mod.iscoroutine(_hres):
                                _hres = await _hres
                            if isinstance(_hres, dict):
                                _herr = _hres.get("error")
                                if _herr:
                                    return _stage_skill_failed(str(_herr), "handler")
                                import json as _hj_local
                                _artifact_key = getattr(stage, 'output_artifact', '') or _skill_name
                                state[_artifact_key] = {
                                    "raw_output": _hj_local.dumps(_hres, ensure_ascii=False),
                                    "elapsed_sec": round(_time.time() - _t0, 2),
                                }
                                # Handler self-repaired the code (auto-repair fixed pytest) → write back
                                # the fixed code to the file-generating stage (uses_file_output, generic field).
                                _fixed_code = str(_hres.get("fixed_code") or "")
                                if _fixed_code:
                                    for _s in (self._config.stages if self._config else []):
                                        if getattr(_s, 'uses_file_output', False):
                                            _code_artifact = getattr(_s, 'output_artifact', '')
                                            if _code_artifact and isinstance(state.get(_code_artifact), dict):
                                                state[_code_artifact]["raw_output"] = _fixed_code
                                            break
                                state["_progress"] = {"stage": _skill_name, "status": "completed",
                                                      "elapsed_sec": round(_time.time() - _t0, 2),
                                                      "backend": "handler", "current_step": 0}
                                self._emit_execution_decision(
                                    stage,
                                    state,
                                    path=(
                                        "hybrid"
                                        if _execution_type == "hybrid"
                                        else "handler"
                                    ),
                                    execution_type=_execution_type,
                                    skill_name=_skill_name,
                                    handler_present=True,
                                    confidence=0.9,
                                )
                                if self._persist_callback:
                                    self._persist_callback(dict(state))
                                _log.getLogger("pipeline_engine").warning(
                                    "Skill %s: handler executed (deterministic)", _skill_name)
                                return state
                    return _stage_skill_failed(
                        f"Skill '{_skill_name}': execution_type={_execution_type} "
                        "handler.py has no callable execute()",
                        "handler",
                    )
                except Exception as _he:
                    _log.getLogger("pipeline_engine").warning(
                        "Skill %s: handler execution failed (no LLM fallback): %s",
                        _skill_name,
                        _he,
                    )
                    return _stage_skill_failed(str(_he), "handler")
            return _stage_skill_failed(
                f"Skill '{_skill_name}': execution_type={_execution_type} but handler.py not found",
                "handler",
            )

        # Prompt skills that claim write/network/exec must not fall through to LLM theater.
        try:
            from core.harness.execution.skill_side_effect_gate import (
                skill_descriptor_from_md_path,
                skill_result_if_unrealized_side_effects,
            )

            _desc = skill_descriptor_from_md_path(_sp) if _os.path.isfile(_sp) else None
            _refused = skill_result_if_unrealized_side_effects(_desc) if _desc else None
            if _refused is not None:
                return _stage_skill_failed(
                    str(_refused.error or "SIDE_EFFECT_UNREALIZED"),
                    "side_effect_gate",
                )
        except Exception as _gate_e:
            _log.getLogger("pipeline_engine").debug(
                "side_effect_gate skipped: %s", _gate_e, exc_info=True
            )

        # Emit node_started event for frontend polling visibility
        try:
            _event_bus.emit(state.get("session_id", state.get("_run_id", "")),
                            "node_started", {"state": dict(state), "node_id": stage.id})
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

        # ── 2. Build context from pipeline state ──
        import json as _json
        _context = ""
        _desc = state.get("description", "")
        if _desc:
            _context += f"## description\n{_desc}\n\n"
        # Rebuild/start: inject dialogue + confirmed PRD baseline so PM regenerates
        # in-scope (overwrite OK) instead of inventing capabilities from a short blurb.
        _hist = state.get("pm_chat_history") or []
        if isinstance(_hist, list) and _hist:
            _hist_lines: List[str] = []
            for _m in _hist[-40:]:
                if not isinstance(_m, dict):
                    continue
                _c = str(_m.get("content") or "").strip()
                if not _c:
                    continue
                _hist_lines.append(f"{_m.get('role', 'user')}: {_c[:3000]}")
            if _hist_lines:
                _context += (
                    "## pm_chat_history (authoritative user requirement dialogue)\n"
                    + "\n".join(_hist_lines)
                    + "\n\n"
                )
        # Canonical app_name — established at project creation, reused by all stages.
        # Downstream stages MUST use this value instead of generating their own name.
        _app_name = state.get("app_name", "")
        if _app_name:
            _context += f"## app_name (must use this value, do not rename)\n{_app_name}\n\n"
        # Canonical project_id — the unique project key, injected for FK linkage.
        _project_id = state.get("project_id", "")
        if _project_id:
            _context += f"## project_id (must use this value, do not rename)\n{_project_id}\n\n"
        # Regenerate feedback — HITL L0/L1 或同阶段 GENERATION_CONTRACT 打回
        _reject_feedback = state.get("_reject_feedback", "")
        if _reject_feedback:
            _rf = str(_reject_feedback)
            if _rf.lstrip().startswith("GENERATION_CONTRACT:"):
                _context += (
                    "\n## GENERATION CONTRACT — FIX BEFORE DELIVERING\n"
                    "Platform admit found BOM↔FILE mismatch. This is NOT human L0/L1 review.\n"
                    "Re-generate the full artifact so every BOM create/bind has a same-named ## FILE:.\n"
                    "Do not invent near-synonym skill/agent names.\n\n"
                    f"{_rf}\n\n---\n"
                )
            elif _rf.lstrip().startswith("UPSTREAM_COVERAGE:"):
                _context += (
                    "\n## UPSTREAM ID COVERAGE — FIX BEFORE DELIVERING\n"
                    "Platform found upstream requirement ids missing from this output. "
                    "This is NOT human L0/L1 review.\n"
                    "Every FR/US (and other requirement ids) from input_artifacts / "
                    "confirmed baseline must appear verbatim — no drop, no renumber.\n\n"
                    f"{_rf}\n\n---\n"
                )
            else:
                _context += (
                    "\n## 🛑 REGENERATE WITH FEEDBACK — YOU MUST FIX THESE ISSUES\n"
                    "You were rejected and must regenerate. Address EVERY issue below.\n"
                    "Before generating your final output, ensure each issue is resolved.\n\n"
                    f"{_rf}\n\n---\n"
                )
        # 上游 SSOT：与 HITL 同一 resolve（stage 声明 → depends_on → Agent 契约）
        # 按键从 state 取正文，不要求键必须是某 stage.output_artifact。
        import json as _ctx_json

        try:
            from core.harness.execution.factory_hitl_prereview import (
                resolve_stage_input_artifact_keys,
            )

            _input_artifacts = resolve_stage_input_artifact_keys(
                stage,
                stages=self._config.stages if self._config else None,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "resolve_stage_input_artifact_keys failed; use stage.input_artifacts",
                exc_info=True,
            )
            _input_artifacts = [
                str(k or "").strip()
                for k in (getattr(stage, "input_artifacts", None) or [])
                if str(k or "").strip()
            ]
        _own_out = str(getattr(stage, "output_artifact", "") or "").strip()
        _loaded_keys: set = set()

        async def _append_full_input(_key: str, _v: dict) -> None:
            nonlocal _context
            # P0: 确定性 digest 工作面（0 LLM）；失败再回退 structured/raw
            try:
                from core.harness.execution.artifact_digest import (
                    build_deterministic_digest,
                    maybe_semantic_digest,
                )

                _digest = build_deterministic_digest(_key, _v)
                if _digest:
                    try:
                        _digest = await maybe_semantic_digest(
                            _key, _v, det_digest=_digest, state=state
                        )
                    except Exception:
                        logging.getLogger(__name__).debug(
                            "maybe_semantic_digest failed", exc_info=True
                        )
                    _context += _digest
                    return
            except Exception:
                logging.getLogger(__name__).debug(
                    "build_deterministic_digest failed", exc_info=True
                )
            try:
                from core.harness.execution.stage_handoff import (
                    format_structured_artifact_block,
                )

                _blk = format_structured_artifact_block(_key, _v)
                if _blk:
                    _context += _blk
                    return
            except Exception:
                logging.getLogger(__name__).debug(
                    "format_structured_artifact_block skipped", exc_info=True
                )
            if _v.get("raw_output"):
                _context += f"## {_key}\n{str(_v['raw_output'])}\n\n"
                return
            # 项目基线（如 prd_data）无 raw_output：结构化 dump
            _context += (
                f"## {_key}\n"
                f"{_ctx_json.dumps(_v, ensure_ascii=False, indent=2)[:12000]}\n\n"
            )

        for _key in _input_artifacts:
            if _key == _own_out or _key in _loaded_keys:
                continue
            _v = state.get(_key)
            if not isinstance(_v, dict):
                continue
            if not (
                _v.get("raw_output")
                or _v.get("functional_requirements")
                or _v.get("title")
                or _v.get("components")
            ):
                continue
            _loaded_keys.add(_key)
            # 确认需求基线：短策略说明 + 正文走同一 input 装配
            if _key == "prd_data":
                _context += (
                    "## confirmed_prd_baseline_policy\n"
                    "input_artifacts includes prd_data (user-confirmed scope). "
                    "Rebuild/regenerate must cover this baseline. "
                    "Do NOT add features, FRs, ACs, or modalities absent from "
                    "pm_chat_history and prd_data.\n\n"
                )
            await _append_full_input(_key, _v)

        # 未列入 input_artifacts 的其他阶段产物：仅摘要（邻接可见，非主证据）
        for _s in (self._config.stages if self._config else []):
            _key = str(getattr(_s, "output_artifact", "") or "").strip()
            if not _key or _key == _own_out or _key in _loaded_keys:
                continue
            _v = state.get(_key, {})
            if not isinstance(_v, dict):
                continue
            if not (
                _v.get("raw_output")
                or _v.get("functional_requirements")
                or _v.get("title")
                or _v.get("components")
            ):
                continue
            _summary = self._summarize_artifact(_v)
            _context += (
                f"## {_key} (summary)\n"
                f"{_ctx_json.dumps(_summary, ensure_ascii=False)[:2000]}\n\n"
            )

        # 兼容：团队未声明 prd_data 时仍注入确认基线（旧 plan_stages）
        if "prd_data" not in _loaded_keys:
            _pd = state.get("prd_data")
            if isinstance(_pd, dict) and (
                _pd.get("title") or _pd.get("functional_requirements")
            ):
                _base = {
                    k: _pd.get(k)
                    for k in (
                        "title",
                        "description",
                        "functional_requirements",
                        "user_stories",
                        "decisions",
                        "constraints",
                        "scope",
                        "open_questions",
                    )
                    if _pd.get(k) is not None
                }
                _context += (
                    "## confirmed_prd_baseline\n"
                    "Rebuild/regenerate must cover this scope. "
                    "Do NOT add features, FRs, ACs, or modalities absent from "
                    "pm_chat_history and this baseline "
                    "(e.g. do not invent OCR/ASR/transcription/extra modules).\n"
                    f"{_json.dumps(_base, ensure_ascii=False, indent=2)[:12000]}\n\n"
                )

        # Inject architecture_mode into context (config-driven; fallback from sibling stages)
        try:
            from core.harness.execution.factory_artifact_sanitize import (
                resolve_architecture_mode,
            )
            _arch_mode = resolve_architecture_mode(
                stage, state, self._config.stages if self._config else None
            )
        except Exception:
            _arch_mode = getattr(stage, 'architecture_mode', '') or state.get("architecture_mode") or "agent"
        state["architecture_mode"] = _arch_mode
        _context = f"## architecture_mode\n{_arch_mode}\n\n" + _context

        # Config-driven: quality_gate.inject_skill_routing_context (+ optional routing_artifact)
        _gate_ctx = getattr(stage, "quality_gate", None) or {}
        if _gate_ctx.get("inject_skill_routing_context"):
            try:
                from core.harness.execution.app_page_skill_inject import (
                    skill_routing_context_block,
                    speech_pipeline_context_block,
                )
                from core.harness.execution.factory_artifact_sanitize import pick_routing_blob
                _aa = pick_routing_blob(state, stage)
                if _aa is None:
                    _rk = _gate_ctx.get("routing_artifact")
                    _aa = state.get(_rk) if _rk else None
                _blk = skill_routing_context_block(_aa or {})
                if _blk:
                    _context = _blk + "\n\n" + _context
                # speech pipeline hint: config key speech_source_artifact (no hardcoded artifact name)
                _spk = _gate_ctx.get("speech_source_artifact")
                _sp_src = state.get(_spk) if _spk else None
                if _sp_src is None:
                    for _v in state.values():
                        if isinstance(_v, dict) and (
                            _v.get("decisions") or _v.get("raw_output") or _v.get("title")
                        ):
                            _sp_src = _v
                            break
                _sp_blk = speech_pipeline_context_block(_sp_src)
                if _sp_blk:
                    _context = _sp_blk + "\n\n" + _context
            except Exception:
                logging.getLogger(__name__).debug(
                    "skill_routing context inject skipped", exc_info=True
                )

        # P1：可绑目录投影注入 agent_engineering（media + 窄 tools；非 capability_registry）
        if _gate_ctx.get("inject_bindable_catalog"):
            try:
                from core.harness.maintenance.asset_admit import format_bindable_catalog_prompt

                _kinds = _gate_ctx.get("bindable_catalog_kinds")
                if isinstance(_kinds, (list, tuple)) and _kinds:
                    _cat_blk = format_bindable_catalog_prompt(_kinds)
                else:
                    _cat_blk = format_bindable_catalog_prompt(("media", "tools"))
                if _cat_blk:
                    _context = _cat_blk + "\n\n" + _context
            except Exception:
                logging.getLogger(__name__).debug(
                    "bindable catalog inject skipped", exc_info=True
                )

        # ── L2: imported existing-code context injection (generic, config-driven) ──
        # Enabled per-stage via PipelineStageConfig.inject_imported_context. Engine only
        # reads referenced files + appends the platform-assembled prompt block
        # (behavior contract / intent anchors live in state.imported_repo, assembled
        # by the platform layer — no business knowledge is hardcoded here).
        try:
            if getattr(stage, 'inject_imported_context', False) and state.get("imported_repo"):
                _imp = state["imported_repo"]
                if isinstance(_imp, dict):
                    _root = str(_imp.get("root") or "")
                    _manifest = _imp.get("manifest") or []
                    _modify = _imp.get("modify_files") or []
                    _ctx_block = ["\n\n## imported existing code (imported_repo)"]
                    # 1) Behavior contract — assembled by platform (business text, §3.4)
                    _behavior = str(_imp.get("behavior_prompt") or "")
                    if _behavior:
                        _ctx_block.append(_behavior)
                    # 2) Intent anchors — assembled by platform (path + declared intent, no guessing)
                    _anchor = str(_imp.get("intent_anchor_block") or "")
                    if _anchor:
                        _ctx_block.append(_anchor)
                    # 3) Full text of referenced files (rewrite basis; 200KB cap each)
                    if _root and _os.path.isdir(_root):
                        _root_abs = _os.path.abspath(_root)
                        for _m in _modify:
                            if not isinstance(_m, dict):
                                continue
                            _rel = str(_m.get("path") or "").lstrip("/")
                            if not _rel or ".." in _rel.split("/"):
                                continue
                            _fp = _os.path.join(_root_abs, _rel)
                            if not _os.path.isfile(_fp) or not _fp.startswith(_root_abs + _os.sep):
                                continue
                            try:
                                with open(_fp, "r", encoding="utf-8", errors="replace") as _fh:
                                    _body = _fh.read(200_000)
                                _ctx_block.append(
                                    f"## file: {_rel} (full content, rewrite basis)\n{_body}")
                            except OSError:
                                continue
                    # 4) Manifest listing for the rest (paths only, token-lean)
                    _mod_paths = {str(_m.get("path") or "") for _m in _modify if isinstance(_m, dict)}
                    _rest = [m for m in _manifest if isinstance(m, dict)
                             and m.get("path") not in _mod_paths]
                    if _rest:
                        _list = "\n".join(
                            f"- {m.get('path','')} ({m.get('size',0)}B)" for m in _rest[:200])
                        if _list:
                            _ctx_block.append(
                                f"## imported file listing (do NOT touch unless listed above)\n{_list}")
                    if len(_ctx_block) > 1:
                        _context += "\n\n".join(_ctx_block)
        except Exception:
            logging.getLogger(__name__).debug(
                "swallowing non-critical exception", exc_info=True)  # best-effort context injection

        # ── 3. Inject document schema into system prompt ──
        # Read $ref from SKILL.md YAML frontmatter (not hardcoded artifact key mapping)
        _schema_text = ""
        try:
            _ref = ""
            if _raw.startswith("---"):
                for _line in _raw.split("\n"):
                    _line = _line.strip()
                    if _line.startswith("$ref:"):
                        _ref = _line.split("$ref:", 1)[1].strip().strip('"').strip("'")
                        break
            if _ref:
                _workspace = _os.path.abspath(_os.path.join(_here, "..", "..", "..", "..", ".."))
                _schema_yaml = _os.path.join(_workspace, "config", "document_schemas.yaml")
                if _os.path.isfile(_schema_yaml):
                    import yaml as _yaml
                    with open(_schema_yaml) as _sf:
                        _schemas = _yaml.safe_load(_sf) or {}
                    _spec = _schemas.get("schemas", {}).get(_ref, {}).get("output_spec", "")
                    if _spec:
                        _schema_text = f"\n\n## Output Format Requirements\n{_spec.strip()}"
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
        if _schema_text:
            _sop_body = _sop_body.replace("\n\n## Output Format Requirements", "") + _schema_text

        # ── 3.4. Apply query rewrite if enabled ──
        _rewrite = getattr(stage, 'enable_query_rewrite', True)
        if _rewrite and _desc and len(_desc) > 10:
            _context += f"\n## original requirement\n{_desc[:2000]}\n"

        # ── 3.5. Domain-aware context injection ──
        # Automatically classify requirement → inject domain prompt + context bus layers.
        # Engine delegates to DomainRouter + ContextBus — no hardcoded domain knowledge.
        # Respects stage.context_profile: "minimal" skips, "code"/"debug"/"deep" inject.
        try:
            if _profile != "minimal":
                from core.harness.knowledge.domain_router import DomainRouter
                from core.harness.knowledge.context_bus import assemble_pipeline_context
                from core.harness.utils.prompt_loader import _sync_resolve

                # 3.5a. Classify requirement to domain (runs in thread pool to avoid blocking event loop)
                # P0-4 修复（2026-08-25）：_prd 此前未定义 → NameError 被吞 → 域注入 100% 失效。
                # 从 state 解析 PRD dict：prd_data 键优先，否则尝试 description 尾部 JSON。
                _prd = {}
                try:
                    _pd = state.get("prd_data")
                    if isinstance(_pd, dict):
                        _prd = _pd
                    else:
                        import json as _prd_json
                        _desc_str = str(_desc or "")
                        if _desc_str:
                            # description 尾部可能带 prd_data 的 JSON dump
                            _tail = _desc_str[-4000:]
                            _start = _tail.find("{")
                            _end = _tail.rfind("}")
                            if 0 <= _start < _end:
                                _cand = _tail[_start:_end + 1]
                                _parsed = _prd_json.loads(_cand)
                                if isinstance(_parsed, dict):
                                    _prd = _parsed
                except Exception:
                    _prd = {}
                _domain_text = _desc or str(_prd.get("title", "")) if isinstance(_prd, dict) else ""
            if not _domain_text:
                _domain_text = getattr(stage, 'phase', '') or _skill_name
            _domain_id = ""
            try:
                import asyncio as _dom_asyncio
                _domain_id = await _dom_asyncio.to_thread(
                    DomainRouter().classify, _domain_text) or ""
            except Exception:
                _domain_id = ""  # best-effort: classification is optional
            if _domain_id:
                try:
                    _domain_prompt = _sync_resolve(f"domain-prompt-{_domain_id}")
                    _sop_body = _domain_prompt + "\n\n" + _sop_body
                except Exception:
                    logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)  # domain has no prompt configured

            # 3.5b. Inject context bus layers (term dictionary + delivery history + self-optimization)
            _cb_parts = []
            assemble_pipeline_context(
                {"description": _desc, "prd_title": str(_prd.get("title", "")) if isinstance(_prd, dict) else ""},
                _cb_parts
            )
            _cb_text = "\n\n".join(_cb_parts).strip()
            if _cb_text:
                _context += f"\n\n## system knowledge context\n{_cb_text[:2000]}\n"
                _context_enriched = True

        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)  # best-effort: engine runs fine without context injection

        # ── 3.5: Capability Profile injection (v3.0) ──
        await self._apply_capability_profile(stage, state)

        # ── v1.0: runtime triple — write to TripleStore during Pipeline execution ──
        try:
            from core.harness.ontology_engine.triple_store import get_triple_store, _make_urn
            _ts = get_triple_store()
            _run_urn = _make_urn("run", state.get("_run_id", "") or state.get("run_id", ""))
            _agent_urn = _make_urn("agent", getattr(stage, 'agent_id', '') or '')
            _skill = getattr(stage, 'skill_name', '') or ''
            if _run_urn and _agent_urn:
                _ts.add(_run_urn, "contains_stage", _agent_urn, 1.0, "runtime_scan", {})
            if _agent_urn and _skill:
                _ts.add(_agent_urn, "uses_skill", _make_urn("skill", _skill), 1.0, "runtime_scan", {})
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

        # ── 4. Execute: LLM or Agent (config-driven via execution_backend) ──
        from core.harness.syscalls.llm import sys_llm_generate
        from core.harness.utils.model_injection import best_model_for_purpose
        from core.harness.execution.generation_protocol import (
            build_chunk_prompt_suffix,
            merge_generation_chunks,
            resolve_chunk_completion_tokens,
            resolve_generation_chunks,
            resolve_stage_max_completion_tokens,
            resolve_stage_purpose,
        )
        from core.schemas_builder import apply_architecture_profile
        apply_architecture_profile(stage)
        _purpose = resolve_stage_purpose(stage)
        _max_completion = resolve_stage_max_completion_tokens(stage)
        _gen_chunks = resolve_generation_chunks(stage)
        _chunk_tokens = (
            resolve_chunk_completion_tokens(stage, _gen_chunks)
            if _gen_chunks > 1
            else _max_completion
        )
        _backend = getattr(stage, 'execution_backend', '') or 'llm'
        try:
            from core.harness.execution.done_verify import missing_completion_standard_reason

            _std_veto = missing_completion_standard_reason(stage)
        except Exception:
            logging.getLogger(__name__).debug(
                "completion standard preflight skipped", exc_info=True
            )
            if bool(getattr(stage, "uses_file_output", False)):
                _std_veto = (
                    "done_verify: completion-standard preflight failed "
                    "(exception; fail-closed for file-output stages)"
                )
            else:
                _std_veto = None
        if _std_veto:
            state["_done_verify_last_reason"] = _std_veto
            return _stage_skill_failed(_std_veto, "done_verify")

        if _backend == "agent":
            # Agent runtime → StageRunner → ReActLoop (tools, hooks, token management)
            _log.getLogger("pipeline_engine").warning(
                "Skill %s: running via StageRunner (execution_backend=agent)", _skill_name)
            _stage_tools = getattr(stage, 'tools', None) or []
            state["_sys_prompt"] = _sop_body
            # 为什么：前端用 output_artifact 对齐阶段列表；skill 名会导致「进行中」匹配失败
            _prog_stage = getattr(stage, "output_artifact", "") or _skill_name
            state["_progress"] = {"stage": _prog_stage, "status": "running", "started_at": _time.time(),
                                  "backend": "agent", "current_step": 0, "skill": _skill_name}
            self._snapshot(state, f"stage_{stage.id}_progress")
            if self._persist_callback:
                self._persist_callback(dict(state))  # immediate: frontend sees "running" now
            _prompt = _context or _desc

            # Background progress polling: snapshot every 5s for real-time frontend visibility
            _poll_active = {"active": True}
            async def _poll_progress():
                _last_step = 0
                while _poll_active["active"]:
                    await asyncio.sleep(5)
                    _cs = int(state.get("step_count", 0) or 0)
                    if _cs and _cs != _last_step:
                        _last_step = _cs
                        state["_progress"]["current_step"] = _cs
                        try:
                            self._snapshot(state, f"stage_{stage.id}_progress")
                        except Exception:
                            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
            _poll_task = asyncio.create_task(_poll_progress())

            try:
                _agent_result = await self._stage_runner.run(_prompt, state, stage=stage, tools=_stage_tools)
            finally:
                _poll_active["active"] = False
                try:
                    await asyncio.wait_for(_poll_task, timeout=3)
                except Exception:
                    logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

            state.pop("_sys_prompt", None)
            # Extract final answer from ReAct dialogue — not the full conversation log
            if hasattr(_agent_result, 'final_answer'):
                _result = str(_agent_result.final_answer or "")
            elif isinstance(_agent_result, dict):
                _result = str(_agent_result.get("final_answer", "") or _agent_result.get("output", ""))
            else:
                _result = str(_agent_result or "")
            _result = _result.replace("```json", "").replace("```", "").strip()
            _elapsed = round(_time.time() - _t0, 2)
            _final_steps = int(state.get("step_count", 0) or 0)
            _agent_failed = (
                _result.startswith("STAGE_ERROR:")
                or bool(state.get("_require_review_incomplete"))
                or bool(state.get("_finalize_hard_fail"))
                or bool(str(state.get("_force_failed_status") or "").strip())
                or str(state.get("error") or "").startswith("done_verify:")
            )
            state["_progress"] = {
                "stage": _skill_name,
                "status": "failed" if _agent_failed else "completed",
                "elapsed_sec": _elapsed,
                "backend": "agent",
                "current_step": _final_steps,
            }
            if _agent_failed:
                _why = _result[len("STAGE_ERROR:") :].strip() if _result.startswith("STAGE_ERROR:") else (
                    str(state.get("_done_verify_last_reason") or state.get("error") or _result)
                )
                state["error"] = _why or _result
                state["phase"] = PipelinePhase.FAILED
                state["_last_action_reason"] = "done_verify_failed"
                if "require_review" in str(state["error"]):
                    state["_require_review_incomplete"] = True
                _fail_key = getattr(stage, "output_artifact", "") or _skill_name
                if _fail_key:
                    state[_fail_key] = {
                        "raw_output": state["error"],
                        "elapsed_sec": _elapsed,
                        "status": "failed",
                        "error": state["error"],
                        "done_verify_veto": state["error"],
                    }
                self._emit_execution_decision(
                    stage,
                    state,
                    path="agent",
                    execution_type=_execution_type,
                    input_artifacts=_input_artifacts if isinstance(_input_artifacts, list) else None,
                    skill_name=_skill_name,
                    handler_present=_os.path.isfile(
                        _os.path.join(_os.path.dirname(_sp), "handler.py")
                    ) if _sp else False,
                    confidence=0.0,
                )
                if self._persist_callback:
                    self._persist_callback(dict(state))
                return state
            self._emit_execution_decision(
                stage,
                state,
                path="agent",
                execution_type=_execution_type,
                input_artifacts=_input_artifacts if isinstance(_input_artifacts, list) else None,
                skill_name=_skill_name,
                handler_present=_os.path.isfile(
                    _os.path.join(_os.path.dirname(_sp), "handler.py")
                ) if _sp else False,
                confidence=0.75,
            )
            try:
                from core.harness.execution.generation_protocol import (
                    record_worksurface_fingerprint,
                )

                record_worksurface_fingerprint(state, stage)
            except Exception:
                logging.getLogger(__name__).debug(
                    "record_worksurface_fingerprint (agent) skipped", exc_info=True
                )
            if self._persist_callback:
                self._persist_callback(dict(state))
        else:
            # Direct LLM call (default, backward-compatible)
            state["_progress"] = {"stage": _skill_name, "status": "running", "started_at": _time.time(),
                                  "backend": "llm", "current_step": 0}
            if self._persist_callback:
                self._persist_callback(dict(state))  # immediate: frontend sees "running"
            try:
                # cost_fuse：超预算 pause，不裁剪宪法
                try:
                    from core.harness.assembly.budget_ledger import cost_fuse_pause

                    if cost_fuse_pause(state):
                        if self._persist_callback:
                            self._persist_callback(dict(state))
                        return state
                except Exception:
                    logging.getLogger(__name__).debug("cost_fuse_pause precheck failed", exc_info=True)
                _llm_tc = {
                    "pipeline_state": state,
                    "purpose": _purpose,
                    "uses_file_output": bool(getattr(stage, "uses_file_output", False)),
                    "deploy_files_to_disk": bool(getattr(stage, "deploy_files_to_disk", False)),
                }
                if _llm_tc["uses_file_output"] or _llm_tc["deploy_files_to_disk"]:
                    _llm_tc["operation"] = "write_file"
                _user_base = str(_context or _desc or "")
                _model_name = best_model_for_purpose(
                    _purpose,
                    messages=[{"role": "user", "content": _user_base}],
                )
                _stage_timeout = getattr(stage, "stage_timeout_seconds", 300)
                _chunk_parts: list = []
                # 分卷：每卷独立 completion 硬顶，合并后作为 stage 产出
                for _ci in range(1, max(1, int(_gen_chunks)) + 1):
                    _suffix = build_chunk_prompt_suffix(
                        _ci,
                        _gen_chunks,
                        prior_tail=_chunk_parts[-1] if _chunk_parts else "",
                    )
                    _user_content = (
                        f"{_user_base}\n\n{_suffix}" if _suffix else _user_base
                    )
                    # bypass-ok: execution_backend_llm
                    _response = await asyncio.wait_for(
                        sys_llm_generate(
                            None,
                            [
                                {"role": "system", "content": _sop_body},
                                {"role": "user", "content": _user_content},
                            ],
                            model_name=_model_name,
                            max_tokens=_chunk_tokens,
                            purpose=_purpose,
                            trace_context=_llm_tc,
                        ),
                        timeout=_stage_timeout,
                    )
                    _part = getattr(_response, "content", "") or str(_response)
                    if _part:
                        _chunk_parts.append(_part)
                    # 为什么：cost_fuse/HITL 可能在 LLM 返回后立刻把 phase 置 paused；
                    # 若丢弃本卷 content，前端会出现「已耗 tok / 待审批但产物为空」。
                    if state.get("cost_fuse_pause") or state.get("phase") == "paused":
                        _art_key = getattr(stage, "output_artifact", "") or _skill_name
                        _partial = (
                            merge_generation_chunks(_chunk_parts)
                            if _gen_chunks > 1
                            else (_chunk_parts[0] if _chunk_parts else "")
                        )
                        if _art_key and _partial:
                            state[_art_key] = {
                                "raw_output": _partial,
                                "elapsed_sec": round(_time.time() - _t0, 2),
                                "status": "partial",
                                "pause_reason": str(
                                    state.get("pause_reason") or "paused"
                                ),
                            }
                            _od = state.get("output_dir", "")
                            if _od and not str(_art_key).startswith("_"):
                                self._write_artifact_file(_od, _art_key, _partial)
                        if self._persist_callback:
                            self._persist_callback(dict(state))
                        return state
                    if _gen_chunks > 1 and not str(_part or "").strip():
                        break
                _result = (
                    merge_generation_chunks(_chunk_parts)
                    if _gen_chunks > 1
                    else (_chunk_parts[0] if _chunk_parts else "")
                )
                # token 上卷：oneshot 已把 pipeline_state 传入 sys_llm_generate，
                # 由 BudgetLedger → rollup_ledger_to_stage_tokens 写入，避免双计。
                # Record success for adaptive model selection
                try:
                    from core.harness.execution.generation_protocol import (
                        record_worksurface_fingerprint,
                    )

                    record_worksurface_fingerprint(state, stage)
                except Exception:
                    logging.getLogger(__name__).debug(
                        "record_worksurface_fingerprint skipped", exc_info=True
                    )
                try:
                    _latency = round((_time.time() - _t0) * 1000, 0)
                    from core.harness.utils.model_injection import _record_success as _pipeline_record_success
                    _pipeline_record_success(
                        best_model_for_purpose(_purpose),
                        latency_ms=_latency, purpose=_purpose)
                except Exception:
                    logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
            except asyncio.TimeoutError:
                _log.getLogger("pipeline_engine").warning(
                    "Skill %s: LLM call timed out after 180s", _skill_name)
                _result = ""
                state["_progress"] = {"stage": _skill_name, "status": "timeout",
                                      "elapsed_sec": 180.0,
                                      "backend": "llm", "current_step": 0}
                if self._persist_callback:
                    self._persist_callback(dict(state))
                # Record failure
                try:
                    from core.harness.utils.model_injection import _record_failure as _pipeline_record_failure
                    _pipeline_record_failure(best_model_for_purpose(_purpose))
                except Exception:
                    logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
                return state
            _elapsed = round(_time.time() - _t0, 2)
            # Stay running until done_verify. Marking completed here showed a green
            # stage before the pre-deploy gate could fail it.
            state["_progress"] = {"stage": _skill_name, "status": "running", "elapsed_sec": _elapsed,
                                  "backend": "llm", "current_step": 0}
        _result = _result.replace("```json", "").replace("```", "").strip()

        # Drop LLM reasoning preambles (步骤1–4 / 方案比较) before storage
        try:
            from core.harness.execution.factory_artifact_sanitize import (
                strip_reasoning_preamble,
            )

            _result = strip_reasoning_preamble(_result)
        except Exception:
            logging.getLogger(__name__).debug(
                "strip_reasoning_preamble skipped", exc_info=True
            )

        # ── Quality gate: configurable per-stage output validation ──
        _gate = getattr(stage, 'quality_gate', {}) or {}
        _min_len = int(_gate.get("min_output_length", 100))
        if not _result or len(_result) < _min_len:
            _artifact_key = getattr(stage, 'output_artifact', '') or _skill_name
            if _artifact_key:
                state[_artifact_key] = {
                    "raw_output": _result or "",
                    "elapsed_sec": round(_time.time() - _t0, 2),
                    "status": "failed",
                }
            state["phase"] = PipelinePhase.FAILED
            state["error"] = f"output shorter than quality_gate.min_output_length={_min_len}"
            state["_last_action_reason"] = "quality_gate_short_output"
            state["_progress"] = {
                "stage": _skill_name,
                "status": "failed",
                "backend": "quality_gate",
            }
            try:
                from core.harness.execution.stage_handoff import write_stage_handoff
                write_stage_handoff(
                    state,
                    stage=stage,
                    artifact_key=_artifact_key,
                    artifact=state.get(_artifact_key),
                    status="failed",
                    error=f"output shorter than quality_gate.min_output_length={_min_len}",
                    stages=self._config.stages if self._config else None,
                )
            except Exception:
                logging.getLogger(__name__).debug(
                    "write_stage_handoff on short output skipped", exc_info=True
                )
            return state

        # ── 4. Store result ──
        _artifact_key = getattr(stage, 'output_artifact', '') or _skill_name
        _elapsed = round(_time.time() - _t0, 2)

        state[_artifact_key] = {"raw_output": _result, "elapsed_sec": _elapsed}

        # Config-driven artifact sanitizers (quality_gate / architecture_mode / test_execution_mode)
        _smeta: Dict[str, Any] = {}
        try:
            from core.harness.execution.factory_artifact_sanitize import (
                apply_stage_output_sanitizers,
            )
            _result, _art, _smeta = apply_stage_output_sanitizers(
                stage=stage,
                state=state,
                result=_result,
                elapsed_sec=_elapsed,
            )
            state[_artifact_key] = _art
            if _smeta:
                logging.getLogger("pipeline_engine").warning(
                    "stage sanitize keys=%s", list(_smeta.keys())
                )
                if isinstance(state.get(_artifact_key), dict):
                    state[_artifact_key]["_sanitize_meta"] = _smeta
            # F3: envelope as soon as artifact is material (UI can poll mid-stage).
            # Not "ok" yet — done_verify / require_review still ahead.
            try:
                from core.harness.execution.stage_handoff import write_stage_handoff
                write_stage_handoff(
                    state,
                    stage=stage,
                    artifact_key=_artifact_key,
                    artifact=state.get(_artifact_key),
                    sanitize_meta=_smeta if isinstance(_smeta, dict) else None,
                    status="pending",
                    stages=self._config.stages if self._config else None,
                )
            except Exception:
                logging.getLogger(__name__).debug(
                    "write_stage_handoff after sanitize skipped", exc_info=True
                )
            # 上游 FR/US 等 id 覆盖（quality_gate.fail_on_upstream_id_coverage；配置驱动，非 agent_id）
            if _gate.get("fail_on_upstream_id_coverage"):
                try:
                    from core.harness.execution.upstream_id_coverage import (
                        collect_upstream_id_coverage_gaps,
                        format_upstream_coverage_feedback,
                    )

                    _cov_keys = _gate.get("upstream_coverage_keys")
                    if isinstance(_cov_keys, str) and _cov_keys.strip():
                        _cov_keys = [_cov_keys.strip()]
                    elif not isinstance(_cov_keys, (list, tuple)):
                        _cov_keys = None
                    _gaps = collect_upstream_id_coverage_gaps(
                        state,
                        stage=stage,
                        artifact=state.get(_artifact_key),
                        stages=self._config.stages if self._config else None,
                        coverage_keys=_cov_keys,
                    )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "upstream_id_coverage check skipped", exc_info=True
                    )
                    _gaps = []
                if _gaps:
                    _msg = "upstream id coverage blocking: " + "; ".join(
                        str(x) for x in _gaps[:8]
                    )
                    _retry_key = (
                        f"_upstream_cov_retry_{getattr(stage, 'id', '') or _skill_name}"
                    )
                    _used = int(state.get(_retry_key) or 0)
                    try:
                        _max_retry = int(_gate.get("upstream_coverage_retries") or 0)
                    except (TypeError, ValueError):
                        _max_retry = 0
                    if _max_retry > 0 and _used < _max_retry:
                        _next = _used + 1
                        state[_retry_key] = _next
                        state["_reject_feedback"] = format_upstream_coverage_feedback(
                            _gaps[:16],
                            attempt=_next,
                            max_attempts=_max_retry,
                        )
                        state.pop(_artifact_key, None)
                        state["error"] = ""
                        state["phase"] = PipelinePhase.EXECUTING
                        state["_constraint_retry_pending"] = True
                        state["_last_action_reason"] = "upstream_coverage_retry"
                        state["_progress"] = {
                            "stage": _skill_name,
                            "status": "running",
                            "backend": "upstream_coverage_retry",
                            "attempt": _next,
                            "max_attempts": _max_retry,
                        }
                        state["_upstream_coverage_defect"] = {
                            "gaps": [str(x) for x in _gaps[:16]],
                            "attempt": _next,
                            "max_attempts": _max_retry,
                            "message": _msg,
                        }
                        logging.getLogger("pipeline_engine").warning(
                            "upstream_coverage_retry stage=%s attempt=%s/%s gaps=%s",
                            getattr(stage, "id", ""),
                            _next,
                            _max_retry,
                            _gaps[:6],
                        )
                        return state
                    if isinstance(state.get(_artifact_key), dict):
                        state[_artifact_key]["status"] = "failed"
                        state[_artifact_key]["error"] = _msg
                    state["phase"] = PipelinePhase.FAILED
                    state["error"] = _msg
                    state["_last_action_reason"] = "quality_gate_upstream_coverage"
                    state["_upstream_coverage_defect"] = {
                        "gaps": [str(x) for x in _gaps[:16]],
                        "attempt": _used,
                        "max_attempts": _max_retry,
                        "message": _msg,
                        "exhausted": True,
                    }
                    state["_progress"] = {
                        "stage": _skill_name,
                        "status": "failed",
                        "backend": "quality_gate",
                    }
                    try:
                        from core.harness.execution.stage_handoff import write_stage_handoff

                        write_stage_handoff(
                            state,
                            stage=stage,
                            artifact_key=_artifact_key,
                            artifact=state.get(_artifact_key),
                            status="failed",
                            error=_msg,
                            stages=self._config.stages if self._config else None,
                        )
                    except Exception:
                        logging.getLogger(__name__).debug(
                            "write_stage_handoff on upstream coverage skipped",
                            exc_info=True,
                        )
                    return state
            # AGENT↔SKILL↔manifest 交叉契约阻断（quality_gate.fail_on_agent_app_contract）
            _blocking = (
                list((_smeta or {}).get("contract_blocking") or [])
                if isinstance(_smeta, dict)
                else []
            )
            # 为什么：无 ## FILE: 时 sanitize 跳过契约扫描，查询改写残稿会以 338 字过 min_length
            if (
                (
                    bool(getattr(stage, "uses_file_output", False))
                    or bool(getattr(stage, "deploy_files_to_disk", False))
                )
                and "## FILE:" not in str(_result or "")
            ):
                _blocking.append("missing_file_blob")
            if _blocking:
                _msg = "agent_app contract blocking: " + "; ".join(
                    str(x) for x in _blocking[:8]
                )
                _retry_key = f"_contract_gen_retry_{getattr(stage, 'id', '') or _skill_name}"
                _used = int(state.get(_retry_key) or 0)
                try:
                    _max_retry = int(_gate.get("contract_generation_retries") or 0)
                except (TypeError, ValueError):
                    _max_retry = 0
                # 同阶段打回：注入 GENERATION_CONTRACT，经 _constraint_retry_pending 再跑本阶段
                # 为什么：契约对齐是生成 Agent 责任；打回在阶段内完成，不产品化为用户「重做」
                if _max_retry > 0 and _used < _max_retry:
                    _next = _used + 1
                    state[_retry_key] = _next
                    state["_reject_feedback"] = format_generation_contract_feedback(
                        list(_blocking)[:16],
                        attempt=_next,
                        max_attempts=_max_retry,
                    )
                    state.pop(_artifact_key, None)
                    state["error"] = ""
                    state["phase"] = PipelinePhase.EXECUTING
                    state["_constraint_retry_pending"] = True
                    state["_last_action_reason"] = "contract_generation_retry"
                    state["_progress"] = {
                        "stage": _skill_name,
                        "status": "running",
                        "backend": "contract_generation_retry",
                        "attempt": _next,
                        "max_attempts": _max_retry,
                    }
                    state["_generation_contract_defect"] = {
                        "blocking": [str(x) for x in list(_blocking)[:16]],
                        "attempt": _next,
                        "max_attempts": _max_retry,
                        "message": _msg,
                    }
                    logging.getLogger("pipeline_engine").warning(
                        "contract_generation_retry stage=%s attempt=%s/%s blocking=%s",
                        getattr(stage, "id", ""),
                        _next,
                        _max_retry,
                        list(_blocking)[:8],
                    )
                    return state
                if isinstance(state.get(_artifact_key), dict):
                    state[_artifact_key]["status"] = "failed"
                    state[_artifact_key]["error"] = _msg
                state["phase"] = PipelinePhase.FAILED
                state["error"] = _msg
                state["_last_action_reason"] = "quality_gate_contract_blocking"
                state["_generation_contract_defect"] = {
                    "blocking": [str(x) for x in list(_blocking)[:16]],
                    "attempt": _used,
                    "max_attempts": _max_retry,
                    "message": _msg,
                    "exhausted": True,
                }
                state["_progress"] = {
                    "stage": _skill_name,
                    "status": "failed",
                    "backend": "quality_gate",
                }
                try:
                    from core.harness.execution.stage_handoff import write_stage_handoff

                    write_stage_handoff(
                        state,
                        stage=stage,
                        artifact_key=_artifact_key,
                        artifact=state.get(_artifact_key),
                        status="failed",
                        error=_msg,
                        stages=self._config.stages if self._config else None,
                    )
                except Exception:
                    logging.getLogger(__name__).debug(
                        "write_stage_handoff on contract blocking skipped",
                        exc_info=True,
                    )
                return state
            # 契约已齐：清掉同阶段生成契约反馈，避免混入后续 L0/L1 人审
            _rf_clear = str(state.get("_reject_feedback") or "")
            if _rf_clear.lstrip().startswith(
                ("GENERATION_CONTRACT:", "UPSTREAM_COVERAGE:")
            ):
                state.pop("_reject_feedback", None)
            # 每个产物归档预审（L0+可选 L1 Ollaya），供 UI 按卡片回看
            try:
                from core.harness.execution.factory_hitl_prereview import (
                    record_stage_artifact_prereview,
                )

                _cfg = getattr(self, "_config", None)
                record_stage_artifact_prereview(
                    state,
                    stage=stage,
                    artifact_key=_artifact_key,
                    stages=getattr(_cfg, "stages", None) if _cfg else None,
                )
            except Exception:
                logging.getLogger(__name__).debug(
                    "record_stage_artifact_prereview skipped", exc_info=True
                )
        except Exception:
            logging.getLogger(__name__).debug(
                "apply_stage_output_sanitizers skipped", exc_info=True
            )

        # ── DONE verify before disk write / chain / deploy ──
        # Agent backend already gated via StageRunner; llm oneshot must not
        # persist ## FILE: blobs or chain skills when require_review fails.
        try:
            from core.harness.execution.done_verify import gate_llm_file_output_stage

            _dv_veto = gate_llm_file_output_stage(
                stage=stage,
                state=state,
                result=str(_result or ""),
                artifact_key=_artifact_key,
                backend=_backend,
            )
            _picked_repair = state.get("_selected_repair_output")
            if not _dv_veto and isinstance(_picked_repair, str) and _picked_repair.strip():
                _result = _picked_repair
        except Exception:
            logging.getLogger(__name__).debug(
                "gate_llm_file_output_stage failed", exc_info=True
            )
            # Fail-closed for file/review stages — never treat exception as pass.
            _dv_cfg = getattr(stage, "done_verify", None)
            if not isinstance(_dv_cfg, dict):
                _dv_cfg = {}
            if (
                bool(_dv_cfg.get("require_review"))
                or bool(getattr(stage, "uses_file_output", False))
                or str(getattr(stage, "review_gate", "") or "").strip().lower()
                not in ("", "none", "off", "false", "0")
            ):
                _dv_veto = (
                    "done_verify: gate_llm_file_output_stage failed "
                    "(exception; fail-closed for file/review stages)"
                )
            else:
                _dv_veto = None
        if _dv_veto:
            _log.getLogger("pipeline_engine").warning(
                "done_verify veto pre-persist: stage=%s backend=%s reason=%s",
                stage.id,
                _backend,
                _dv_veto[:160],
            )
            state["error"] = _dv_veto
            state["_done_verify_last_reason"] = _dv_veto
            state["_last_action_reason"] = "done_verify_failed"
            state["phase"] = PipelinePhase.FAILED
            state["_progress"] = {
                "stage": stage.id,
                "status": "failed",
                "backend": "done_verify",
            }
            if "require_review" in _dv_veto:
                state["_require_review_incomplete"] = True
            _art = state.get(_artifact_key)
            if isinstance(_art, dict):
                _art = dict(_art)
                _art["status"] = "failed"
                _art["error"] = _dv_veto
                _art["done_verify_veto"] = _dv_veto
                state[_artifact_key] = _art
            try:
                from core.harness.execution.stage_handoff import write_stage_handoff

                write_stage_handoff(
                    state,
                    stage=stage,
                    artifact_key=_artifact_key,
                    artifact=state.get(_artifact_key),
                    status="failed",
                    error=_dv_veto,
                    stages=self._config.stages if self._config else None,
                )
            except Exception:
                logging.getLogger(__name__).debug(
                    "write_stage_handoff on done_verify veto skipped", exc_info=True
                )
            return state

        # Handoff was pending until done_verify; promote to ok before persist/deploy.
        try:
            from core.harness.execution.stage_handoff import write_stage_handoff

            write_stage_handoff(
                state,
                stage=stage,
                artifact_key=_artifact_key,
                artifact=state.get(_artifact_key),
                status="ok",
                stages=self._config.stages if self._config else None,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "write_stage_handoff after done_verify skipped", exc_info=True
            )

        # Write artifact to filesystem only after done_verify (authoritative storage)
        _out_dir = state.get("output_dir", "")
        if _out_dir and _artifact_key and not str(_artifact_key).startswith("_"):
            _to_write: Any = _result
            _stored = state.get(_artifact_key)
            if isinstance(_stored, dict) and _stored.get("raw_output"):
                _to_write = _stored.get("raw_output")
            elif isinstance(_stored, (dict, list)) and not _to_write:
                _to_write = _stored
            if _to_write:
                self._write_artifact_file(_out_dir, _artifact_key, _to_write)

        # ── Stage trace: structured metadata for reasoning visibility ──
        # agent backend doesn't set _response — default to None for safe trace access
        _resp = locals().get('_response')
        _model_name = best_model_for_purpose(_purpose)
        _model_meta = {}
        try:
            from core.harness.utils.model_injection import best_model_for_purpose_with_meta
            _model_meta = best_model_for_purpose_with_meta(_purpose)
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
        state[f"_trace_{stage.id}"] = {
            "stage_id": stage.id,
            "agent_id": getattr(stage, 'agent_id', '') or '',
            "phase": getattr(stage, 'phase', '') or '',
            "skill_name": _skill_name,
            "model_name": _model_name,
            "model_purpose": _purpose,
            "output_size": len(_result),
            "elapsed_sec": _elapsed,
            "tokens_used": getattr(_resp, 'usage', {}).get('total_tokens', 0) if hasattr(_resp, 'usage') else 0,
            "retry_count": state.get(f"_retry_{stage.id}", 0),
            "failure_strategy": getattr(stage, 'failure_strategy', 'fail_pipeline') or 'fail_pipeline',
            "strategy": "skill_dispatch",
            "model_tier": _model_meta.get("model_tier", ""),
            "complexity_range": [],
            "domain_id": _domain_id,
            "context_enriched": _context_enriched,
        }

        # ── Decision trace + E3 execution path card ──
        _conf = 0.7
        if _result:
            _stripped = _result.strip()
            if "## FILE:" in _result or (_stripped.startswith("{") and _stripped.endswith("}")):
                _conf = 0.85
            elif len(_result) < 200:
                _conf = 0.5
        self._emit_execution_decision(
            stage,
            state,
            path="llm",
            execution_type=_execution_type,
            input_artifacts=_input_artifacts if isinstance(_input_artifacts, list) else None,
            skill_name=_skill_name,
            handler_present=_os.path.isfile(
                _os.path.join(_os.path.dirname(_sp), "handler.py")
            ) if _sp else False,
            confidence=_conf,
        )

        # ── Cost budget: accumulate USD from tokens × price (config-driven) ──
        try:
            from core.harness.execution.cost_budget import cost_for as _cost_for
            _tokens_total = getattr(_resp, 'usage', {}).get('total_tokens', 0) if hasattr(_resp, 'usage') else 0
            if not _tokens_total:
                _tokens_total = int(state.get("_stage_tokens_used", 0) or 0)
            if _tokens_total:
                _delta = _cost_for(_model_name, _tokens_total, 0)
                state["cost_used_usd"] = round(state.get("cost_used_usd", 0.0) + _delta, 6)
        except Exception:  # noqa: best-effort-cost — cost tracking is non-critical
            pass

        _log.getLogger("pipeline_engine").warning(
            "Skill %s OK: stage=%s output=%d chars", _skill_name, stage.id, len(_result))

        # ── 5.5. Chain next skill only after done_verify passed ──
        _chain_skill = getattr(stage, 'chain_skill_after', '') or ''
        if _chain_skill:
            _chain_result_key = (getattr(stage, 'test_result_key', '') or _artifact_key) + "_exec"
            state = await self._run_chained_skill(_chain_skill, state, _artifact_key, _chain_result_key)
            if state.get("phase") == PipelinePhase.FAILED:
                return state

        _prog = state.get("_progress")
        if isinstance(_prog, dict) and str(_prog.get("status") or "") == "running":
            _prog["status"] = "completed"
            if self._persist_callback:
                self._persist_callback(dict(state))

        # ── 5.6. Deploy files to disk if configured ──
        # Scaffold sets deploy_files_to_disk. Later uses_file_output stages
        # (frontend/backend slices) write into the same workspace without
        # hardcoding agent_id — they follow `_deploy_files_dir` from a prior deploy.
        _already_dir = str(state.get("_deploy_files_dir") or "").strip()
        _want_deploy = bool(getattr(stage, "deploy_files_to_disk", False))
        if (
            not _want_deploy
            and getattr(stage, "uses_file_output", False)
            and _already_dir
        ):
            _want_deploy = True
        _art_now = state.get(_artifact_key)
        _has_file_blob = "## FILE:" in str(_result or "")
        _has_file_list = (
            isinstance(_art_now, dict)
            and isinstance(_art_now.get("files"), list)
            and bool(_art_now.get("files"))
        )
        # Agent 工厂兜底：agent_app + FILE 包 → 必须落盘。
        # 即便自定义团队漏配 deploy_files_to_disk / architecture_mode
        # （seeds 有、canvas 团队常无；空 mode 也按工厂产物形态推断）。
        if not _want_deploy and (_has_file_blob or _has_file_list):
            _oa = str(getattr(stage, "output_artifact", "") or _artifact_key or "").strip()
            if _oa == "agent_app":
                _am = str(
                    getattr(stage, "architecture_mode", "")
                    or state.get("architecture_mode")
                    or state.get("factory_mode")
                    or ""
                ).strip().lower()
                if _am in ("", "auto", "agent", "hybrid"):
                    _want_deploy = True
        if _want_deploy and (_has_file_blob or _has_file_list):
            self._deploy_result_files(state, stage, _result)

        # ── 6. HITL gate: pause pipeline if stage requires human approval ──
        if getattr(stage, 'hitl', False):
            state["phase"] = "paused"
            state["_hitl_stage_id"] = stage.id
            state["_hitl_phase_name"] = getattr(stage, 'hitl_phase', '') or 'review'
            # 为什么：缺 output_artifact 时必须落到实际写入的 state 键，否则工厂「阶段产出」空白
            _hitl_art = (
                str(getattr(stage, "output_artifact", "") or "").strip()
                or str(_artifact_key or "").strip()
                or str(getattr(stage, "skill_name", "") or "").strip()
                or str(getattr(stage, "id", "") or "").strip()
            )
            state["_hitl_output_artifact"] = _hitl_art
            # 工厂进度行按 id/skill/artifact/agent_id 查找；ledger 常只写其一 → 镜像补齐
            try:
                _bucket = state.get("stage_tokens")
                if isinstance(_bucket, dict):
                    _aliases = [
                        str(x or "").strip()
                        for x in (
                            getattr(stage, "id", ""),
                            _hitl_art,
                            getattr(stage, "skill_name", "") or _skill_name,
                            getattr(stage, "agent_id", ""),
                        )
                        if str(x or "").strip()
                    ]
                    _src = None
                    for _a in _aliases:
                        _e = _bucket.get(_a)
                        if isinstance(_e, dict) and (
                            int(_e.get("tokens") or 0) > 0 or _e.get("model")
                        ):
                            _src = dict(_e)
                            break
                    if _src is not None:
                        for _a in _aliases:
                            _cur = _bucket.get(_a)
                            _empty = not isinstance(_cur, dict) or (
                                int(_cur.get("tokens") or 0) <= 0
                                and not _cur.get("model")
                            )
                            if _empty:
                                _bucket[_a] = dict(_src)
            except Exception:
                logging.getLogger(__name__).debug(
                    "HITL token alias mirror skipped", exc_info=True
                )
            self._audit_hitl(state, "hitl_paused", detail=f"stage:{stage.id}")
            _log.getLogger("pipeline_engine").warning(
                "HITL paused: stage=%s phase=%s art=%s",
                stage.id,
                state["_hitl_phase_name"],
                _hitl_art,
            )

        # Emit node_ended event for frontend polling visibility
        try:
            _event_bus.emit(state.get("session_id", state.get("_run_id", "")),
                            "node_ended", {"state": dict(state), "node_id": stage.id,
                                           "elapsed": round(_time.time() - _t0, 2)})
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

        # Persist state immediately — each stage completion writes to disk
        try:
            if self._persist_callback:
                self._persist_callback(dict(state))
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

        # ── Online evolution: non-blocking incremental evolution trigger ──
        # Fires for self_evolving/collaborative profiles after a stage completes.
        try:
            from core.harness.infrastructure.hooks.online_evolution import get_online_evolution, OnlineEvolution
            _evo: OnlineEvolution = get_online_evolution()
            _evo_result = await _evo.on_post_loop(state)
            if _evo_result and isinstance(_evo_result, dict) and _evo_result.get("online_evolution_triggered"):
                state["_online_evolution_triggered"] = _evo_result["online_evolution_triggered"]
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

        return state


    async def _run_chained_skill(self, skill_name: str, state: PipelineState,
                                  upstream_artifact_key: str, result_artifact_key: str) -> PipelineState:
        """Generic: load a skill SOP, feed it the upstream artifact, run via StageRunner→ReActLoop.

        The engine knows NOTHING about what the skill does — it just loads SKILL.md,
        passes the upstream raw_output as context, and runs the skill through the
        ReAct loop so the agent can use tools (e.g., core_chat for test execution).
        """
        import os as _os, json as _json, logging as _log, time as _time
        _t0 = _time.time()
        _log = _log.getLogger("pipeline_engine")

        # 1. Load SOP from SKILL.md
        _here = _os.path.dirname(_os.path.abspath(__file__))
        _sp = _os.path.join(_here, "..", "..", "engine", "skills", skill_name, "SKILL.md")
        _sp = _os.path.abspath(_sp)
        _alt = get_aiplat_data_dir(f"skills/{skill_name}/SKILL.md")
        if not _os.path.isfile(_sp):
            _sp = _alt
        if not _os.path.isfile(_sp):
            _log.warning("chained skill '%s': SKILL.md not found", skill_name)
            return state
        with open(_sp, "r") as _sf:
            _raw = _sf.read()
        _sop = _raw.split("---", 2)[2].strip() if _raw.startswith("---") else _raw
        if not _sop:
            _log.warning("chained skill '%s': empty SOP", skill_name)
            return state

        # 2. Build context from upstream artifact + agent metadata
        _upstream = state.get(upstream_artifact_key, {})
        _upstream_text = _upstream.get("raw_output", "") if isinstance(_upstream, dict) else str(_upstream)
        if not _upstream_text:
            _log.warning("chained skill '%s': no upstream content in '%s'", skill_name, upstream_artifact_key)
            return state

        _agent_name = state.get("_generated_agent", "")
        _prompt = f"Execute skill {skill_name}:\n\nUpstream artifacts:\n{_upstream_text[:24000]}"
        if _agent_name:
            _prompt += f"\n\nAgent under test: {_agent_name}"

        _log.warning("chained skill '%s': executing via StageRunner (%d chars upstream)", skill_name, len(_upstream_text))
        # Track step count from upstream test_questions for progress display
        _total_steps = 1
        try:
            _parsed = _json.loads(_upstream_text)
            _qs = _parsed.get("test_questions", [])
            _total_steps = len(_qs) if isinstance(_qs, list) and _qs else 1
        except Exception:
            try:
                _jstart = _upstream_text.find('{')
                _jend = _upstream_text.rfind('}')
                if _jstart >= 0 and _jend > _jstart:
                    _qs = _json.loads(_upstream_text[_jstart:_jend+1]).get("test_questions", [])
                    _total_steps = len(_qs) if isinstance(_qs, list) and _qs else 1
            except Exception:
                logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
        state["_progress"] = {"stage": skill_name, "status": "running", "started_at": _time.time(), "total_steps": _total_steps}

        # 3. Run via StageRunner → ReActLoop (enables tool calls like core_chat)
        try:
            from core.schemas_builder import PipelineStageConfig
            _chain_stage = PipelineStageConfig(
                id=f"chained_{skill_name}",
                agent_id="chained_skill",
                order=0,
                required_skills=[skill_name],
                max_consecutive_llm_failures=3,
                failure_strategy="skip_stage",
                skill_model_purpose="agent",  # route to agent profile for capability-driven model selection
            )
            state["_sys_prompt"] = _sop
            import asyncio as _asyncio
            _result = await _asyncio.wait_for(
                self._stage_runner.run(_prompt, state, stage=_chain_stage),
                # P1-6 修复（2026-08-25）：原引用未定义变量 stage → NameError 被吞 →
                # 链式技能永不执行。改用本函数内已定义的 _chain_stage（PipelineStageConfig）。
                timeout=getattr(_chain_stage, 'stage_timeout_seconds', 300),
            )
            state.pop("_sys_prompt", None)
        except _asyncio.TimeoutError:
            state.pop("_sys_prompt", None)
            _log.warning("chained skill '%s': timed out after 180s", skill_name)
            _elapsed = round(_time.time() - _t0, 1)
            state["_progress"] = {"stage": skill_name, "status": "timeout", "elapsed_sec": _elapsed, "total_steps": state.get("_progress", {}).get("total_steps", 1)}
            return state
        except Exception as _e:
            state.pop("_sys_prompt", None)
            _log.warning("chained skill '%s': StageRunner failed: %s", skill_name, str(_e)[:200])
            state["_progress"] = {"stage": skill_name, "status": "error", "error": str(_e)[:200]}

            return state

        _result = str(_result or "")
        _result = _result.replace("```json", "").replace("```", "").strip()

        if _result.startswith("STAGE_ERROR:") or state.get("_require_review_incomplete"):
            _why = (
                _result[len("STAGE_ERROR:") :].strip()
                if _result.startswith("STAGE_ERROR:")
                else str(state.get("_done_verify_last_reason") or state.get("error") or _result)
            )
            state["error"] = _why or _result
            state["phase"] = PipelinePhase.FAILED
            state["_last_action_reason"] = "done_verify_failed"
            state["_progress"] = {
                "stage": skill_name,
                "status": "failed",
                "elapsed_sec": round(_time.time() - _t0, 2),
            }
            if result_artifact_key:
                state[result_artifact_key] = {
                    "raw_output": state["error"],
                    "status": "failed",
                    "error": state["error"],
                }
            return state

        if not _result or len(_result) < 50:
            _log.warning("chained skill '%s': empty/short result (%d chars)", skill_name, len(_result))
            return state

        # 4. Store result
        _elapsed = round(_time.time() - _t0, 2)
        state[result_artifact_key] = {"raw_output": _result, "elapsed_sec": _elapsed}
        _out_dir = state.get("output_dir", "")
        if _out_dir and result_artifact_key and _result and not result_artifact_key.startswith("_"):
            self._write_artifact_file(_out_dir, result_artifact_key, _result)
        state["_progress"] = {"stage": skill_name, "status": "completed", "elapsed_sec": _elapsed}
        _log.warning("chained skill '%s': OK (%d chars, %.1fs → %s)", skill_name, len(_result), _elapsed, result_artifact_key)
        return state

    @staticmethod
    def _write_artifact_file(output_dir: str, artifact_key: str, content: Any) -> str:
        """Write pipeline artifact to filesystem. Returns file path."""
        import os as _os2
        if not output_dir or not artifact_key or content is None or content == "":
            return ""
        try:
            _os2.makedirs(output_dir, exist_ok=True)
            path = _os2.path.join(output_dir, f"{artifact_key}.json")
            if isinstance(content, (dict, list)):
                body = json.dumps(content, ensure_ascii=False, indent=2)
            else:
                body = str(content)
            if not body.strip():
                return ""
            with open(path, "w", encoding="utf-8") as f:
                f.write(body)
            return path
        except Exception:
            return ""  # best-effort; SQLite still has the truncated version

    def _deploy_result_files(self, state, stage, _result: str) -> None:
        """Generic: parse ## FILE: blocks from output and write to project directory.

        No business logic — engine doesn't know (or care) what AGENT.md or SKILL.md mean.
        It just writes the files the LLM told it to write.
        """
        import re as _re, os as _os2, logging as _log
        _log = _log.getLogger("pipeline_engine")

        _target = (getattr(stage, 'deploy_files_target_dir', '') or '').strip()
        if not _target:
            _target = str(state.get("_deploy_files_dir") or "").strip()
        if not _target:
            # Default: ~/.aiplat/apps/{project_id}/current
            _pid = state.get("project_id", "") or state.get("_project_id", "")
            _home = get_aiplat_home()
            _target = _os2.path.join(_home, "apps", _pid, "current")
        _os2.makedirs(_target, exist_ok=True)
        state["_deploy_files_dir"] = _target
        _log.warning("deploy: writing files to %s", _target)

        _count = 0
        # L3: drop "## UNCHANGED: <path>" markers (generic output-format convention —
        # file declared unchanged by the producer must not pollute ## FILE: blocks;
        # the platform merge layer decides what to copy from the imported originals).
        _result = _re.sub(r'^#{2,4}\s*UNCHANGED:\s*[^\n]*$', '', _result, flags=_re.MULTILINE)
        for _block in _re.split(r'^#{2,4}\s*FILE:\s*', _result, flags=_re.MULTILINE)[1:]:
            _lines = _block.strip().split("\n", 1)
            if len(_lines) < 2:
                continue
            _fname = _lines[0].strip()
            _content = _lines[1].strip()
            _content = _re.sub(r'^```\w*\n?', '', _content)
            _content = _re.sub(r'\n?```\s*$', '', _content)
            # Strip leaked fence language tags (python / ts / yaml / …) — same set as
            # test_executor._lang_tag_pattern. Bare "python" as whole file breaks import.
            _content = _re.sub(
                r'^(python3?|json|bash|sh|yaml|yml|typescript|javascript|js|ts|tsx|jsx|sql)\s*(?:\n|$)',
                '',
                _content,
                count=1,
                flags=_re.IGNORECASE,
            )
            # Strip leaked YAML terminators from JSON files (trailing ---)
            if _fname.endswith(".json") and _content.rstrip().endswith("---"):
                _content = _re.sub(r'\n?---\s*$', '', _content)
            # P0-3：LLM 可控文件名经 _resolve_agent_app_deploy_path /
            # _safe_join 约束——防穿越；agent_app 的 ~/.aiplat/apps/{app}/ 写入白名单。
            try:
                _full = _resolve_agent_app_deploy_path(_target, _fname)
            except ValueError as _ve:
                _log.warning("deploy: blocked path traversal: %s (%s)", _fname, _ve)
                continue
            try:
                write_deploy_file(_full, _content)
                _count += 1
            except Exception as _we:
                _log.warning("deploy: failed to write %s: %s", _fname, _we)
        if _count == 0:
            _art = state.get(getattr(stage, "output_artifact", "") or "")
            if isinstance(_art, dict):
                for _f in _art.get("files") or []:
                    if not isinstance(_f, dict):
                        continue
                    _fname = str(_f.get("path") or "").strip()
                    _content = str(_f.get("content") or _f.get("code") or "")
                    if not _fname or not _content.strip():
                        continue
                    try:
                        _full = _resolve_agent_app_deploy_path(_target, _fname)
                    except ValueError as _ve:
                        _log.warning("deploy: blocked path traversal: %s (%s)", _fname, _ve)
                        continue
                    try:
                        _body = _content if _content.endswith("\n") else _content + "\n"
                        write_deploy_file(_full, _body)
                        _count += 1
                    except Exception as _we:
                        _log.warning("deploy: failed to write %s: %s", _fname, _we)
        _log.warning("deploy: wrote %d files", _count)
        # 为什么：历史 invent 目录（如 video_vision）不会被「只写 FILE」覆盖删除；
        # 当 Path0 规范名 sibling 已存在时，按目录别名表安全剪枝（不删未知自定义 Skill）。
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import (
                prune_invent_alias_skill_dirs,
            )

            _app_homes = set()
            for _probe in (_target,):
                _p = _os2.path.abspath(_os2.path.expanduser(str(_probe or "")))
                # …/apps/<app>/current → parent; …/apps/<app> → self
                if _os2.path.basename(_p) == "current":
                    _app_homes.add(_os2.path.dirname(_p))
                elif _os2.path.basename(_os2.path.dirname(_p)) == "apps":
                    _app_homes.add(_p)
            # Also prune when ## FILE: wrote under ~/.aiplat/apps/<app>/skills
            for _block in _re.split(r"^#{2,4}\s*FILE:\s*", str(_result or ""), flags=_re.MULTILINE)[
                1:
            ]:
                _fline = (_block.strip().split("\n", 1) or [""])[0].strip()
                _m = _re.search(r"[/\\]apps[/\\]([^/\\]+)[/\\]", _fline)
                if _m:
                    _app_homes.add(_os2.path.join(get_aiplat_home(), "apps", _m.group(1)))
            for _ah in sorted(_app_homes):
                _rm = prune_invent_alias_skill_dirs(_ah)
                if _rm:
                    _log.warning("deploy: pruned invent skill dirs under %s: %s", _ah, _rm)
        except Exception as _pe:
            _log.debug("deploy: invent skill prune skipped: %s", _pe)

        # 为什么：多轮工厂落盘会残留旧 Agent/Skill 目录；只写 FILE 不会删孤儿。
        # 按本轮 agent_manifest 剪枝（任意 app；不按业务名特判）。
        try:
            from core.harness.execution.factory_artifact_sanitize import (
                prune_deployed_app_to_manifest,
            )

            _app_homes2 = set()
            for _probe in (_target,):
                _p = _os2.path.abspath(_os2.path.expanduser(str(_probe or "")))
                if _os2.path.basename(_p) == "current":
                    _app_homes2.add(_os2.path.dirname(_p))
                elif _os2.path.basename(_os2.path.dirname(_p)) == "apps":
                    _app_homes2.add(_p)
            for _block in _re.split(r"^#{2,4}\s*FILE:\s*", str(_result or ""), flags=_re.MULTILINE)[
                1:
            ]:
                _fline = (_block.strip().split("\n", 1) or [""])[0].strip()
                _m = _re.search(r"[/\\]apps[/\\]([^/\\]+)[/\\]", _fline)
                if _m:
                    _app_homes2.add(_os2.path.join(get_aiplat_home(), "apps", _m.group(1)))
            for _ah in sorted(_app_homes2):
                _pm = prune_deployed_app_to_manifest(_ah)
                if _pm.get("removed_agents") or _pm.get("removed_skills") or _pm.get(
                    "removed_root_agent_md"
                ):
                    _log.warning("deploy: pruned orphans under %s: %s", _ah, _pm)
        except Exception as _ppe:
            _log.debug("deploy: manifest orphan prune skipped: %s", _ppe)

