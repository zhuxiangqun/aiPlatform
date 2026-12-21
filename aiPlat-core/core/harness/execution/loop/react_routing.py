"""ReAct routing 观测 emit（从 _facade 迁出，Phase 2）。
职责：routing_decision_id、编码策略档位、routing/skill 候选快照与 explain。
非目标：tool/skill 实际调度、file syscall fallback。
"""
from __future__ import annotations
import logging
import os
import re
import time
import uuid
from typing import Any
from core.harness.interfaces.loop import LoopState
from core.harness.kernel.runtime import get_kernel_runtime

class ReActRoutingMixin:
    """ReActLoop 的 routing 可观测性 mixin（无独立状态）。"""
    def _init_routing_id(self, state: LoopState) -> str:
        routing_id = f"rtd_{uuid.uuid4().hex[:16]}"
        state.context["_routing_decision_id"] = routing_id
        return routing_id

    def _coding_policy_profile_for_skill(self, skill_obj: Any, state: LoopState) -> str:
        try:
            config = getattr(skill_obj, "_config", None) or getattr(skill_obj, "get_config", lambda: None)()
            meta = getattr(config, "metadata", None) if config is not None else None
            meta = meta if isinstance(meta, dict) else {}
            # Align with skill registry / PolicyGate: coding = file-output or uses_code_skill.
            is_coding = bool(meta.get("uses_code_skill") or meta.get("uses_file_output"))
            if not is_coding:
                return "off"
            from core.harness.utils.coding_intensity import (
                intensity_to_policy_profile,
                resolve_coding_intensity,
            )
            scope = str(state.context.get("skill_scope") or "engine").lower()
            inten = resolve_coding_intensity(
                explicit=state.context.get("_coding_intensity")
                or state.context.get("coding_intensity"),
                state=state.context if isinstance(state.context, dict) else None,
                scope=scope,
                default="full",
            )
            state.context["_coding_intensity"] = inten
            return intensity_to_policy_profile(inten)
        except Exception:
            return "off"

    async def _emit_routing_decision(
        self, state: LoopState, routing_decision_id: str,
        selected_kind: str, selected_name: str = "", query_excerpt: str = "",
    ) -> None:
        try:
            runtime = get_kernel_runtime()
            store = getattr(runtime, "execution_store", None) if runtime else None
            if store is None:
                return
            qx = str(query_excerpt or "").strip()
            if not qx:
                try:
                    msgs = state.context.get("messages") if isinstance(state.context.get("messages"), list) else []
                    for m in reversed(msgs):
                        if isinstance(m, dict) and str(m.get("role") or "").lower() == "user":
                            qx = str(m.get("content") or "").strip()
                            break
                except Exception:
                    qx = ""
                if not qx:
                    qx = str(state.context.get("task") or "").strip()
            end_ts = time.time()
            await store.add_syscall_event({
                "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),
                "span_id": f"routing:decision:{state.context.get('_agent_id') or 'react'}:{int(getattr(state, 'step_count', 0) or 0)}",
                "parent_span_id": state.context.get("_current_step_span_id") or "",
                "run_id": state.context.get("_run_id") or state.context.get("run_id"),
                "tenant_id": state.context.get("tenant_id"),
                "kind": "routing",
                "name": "routing_decision",
                "status": "decision",
                "start_time": end_ts, "end_time": end_ts, "duration_ms": 0.0,
                "args": {
                    "routing_decision_id": routing_decision_id,
                    "step_count": int(getattr(state, "step_count", 0) or 0),
                    "selected_kind": str(selected_kind),
                    "selected_name": str(selected_name or ""),
                    "selected_skill_id": str(selected_name or "") if str(selected_kind) == "skill" else "",
                    "coding_policy_profile": str(state.context.get("_coding_policy_profile") or "off"),
                    "query_excerpt": qx[:220],
                },
                "created_at": end_ts,
            })
        except Exception as e:
            logging.warning(str(e), exc_info=True)

    async def _emit_skill_candidates_snapshot(
        self, state: LoopState, routing_decision_id: str,
        selected_kind: str, selected_name: str = "",
    ) -> list:
        if os.getenv("AIPLAT_ENABLE_ROUTING_OBSERVABILITY", "") not in ("1", "true", "yes"):
            return []
        try:
            runtime = get_kernel_runtime()
            store = getattr(runtime, "execution_store", None) if runtime else None
            if store is None:
                return []
            q = ""
            try:
                msgs = state.context.get("messages") if isinstance(state.context.get("messages"), list) else []
                for m in reversed(msgs):
                    if isinstance(m, dict) and str(m.get("role") or "").lower() == "user":
                        q = str(m.get("content") or "").strip()
                        break
            except Exception:
                q = ""
            if not q:
                q = str(state.context.get("task") or "").strip()
            if not q:
                return []

            def _norm(s: str) -> str:
                s0 = str(s or "").lower().strip()
                s0 = re.sub(r"[\s\-\._/]+", " ", s0)
                s0 = re.sub(r"[^\w\u4e00-\u9fff ]+", "", s0)
                return s0.strip()

            def _tokenize(s: str) -> set:
                s0 = _norm(s)
                if not s0:
                    return set()
                toks = set()
                for w in s0.split():
                    if len(w) >= 2:
                        toks.add(w)
                for seg in re.findall(r"[\u4e00-\u9fff]{2,}", s0):
                    for i in range(0, max(0, len(seg) - 1)):
                        toks.add(seg[i:i + 2])
                return toks

            qt = _tokenize(q)
            if not qt:
                return []
            candidates: list = []

            async def _scan_mgr(mgr, scope0):
                if mgr is None:
                    return
                try:
                    skills = await mgr.list_skills(None, None, 400, 0)
                except Exception:
                    skills = []
                for s in skills or []:
                    try:
                        sid = str(getattr(s, "id", "") or "")
                        nm = str(getattr(s, "name", "") or "")
                        from core.harness.routing.skill_routing import skill_trigger_text
                        desc = skill_trigger_text(str(getattr(s, "description", "") or ""))
                        meta = getattr(s, "metadata", None)
                        meta = meta if isinstance(meta, dict) else {}
                        skill_kind = str(meta.get("skill_kind") or "rule")
                        tc = meta.get("trigger_conditions") or meta.get("trigger_keywords") or []
                        kw = meta.get("keywords") if isinstance(meta.get("keywords"), dict) else {}
                        blob = " ".join([nm, desc,
                            " ".join([str(x) for x in (tc or [])]),
                            " ".join([str(x) for x in (kw.get("objects") or [])]),
                            " ".join([str(x) for x in (kw.get("actions") or [])]),
                            " ".join([str(x) for x in (kw.get("constraints") or [])])])
                        st = _tokenize(blob)
                        if not st:
                            continue
                        inter = qt & st
                        if not inter:
                            continue
                        score = float(len(inter))
                        for t in (tc or [])[:10]:
                            if str(t or "").strip() and str(t).strip() in q:
                                score += 3.0
                                break
                        perm = None; exec_perm = None
                        try:
                            # DI: resolve_skill_permission via SkillPermissionResolver (see integration.py _ensure_di), resolve_executable_skill_permission
                            from core.api.core_facade import resolve_skill_permission, resolve_executable_skill_permission
                            perm = resolve_skill_permission(nm)
                            if skill_kind == "executable":
                                exec_perm = resolve_executable_skill_permission(nm)
                        except Exception as e:
                            logging.warning(str(e), exc_info=True)
                        candidates.append({
                            "skill_id": sid, "name": nm, "scope": scope0, "skill_kind": skill_kind,
                            "score": score, "overlap": sorted(list(inter))[:12],
                            "perm": perm, "exec_perm": exec_perm,
                        })
                    except Exception:
                        continue

            await _scan_mgr(getattr(runtime, "workspace_skill_manager", None), "workspace")
            await _scan_mgr(getattr(runtime, "skill_manager", None), "engine")
            candidates.sort(key=lambda x: float(x.get("score") or 0.0), reverse=True)
            top = candidates[:8]
            end_ts = time.time()
            await store.add_syscall_event({
                "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),
                "run_id": state.context.get("_run_id") or state.context.get("run_id"),
                "tenant_id": state.context.get("tenant_id"),
                "kind": "routing", "name": "skill_candidates_snapshot", "status": "snapshot",
                "start_time": end_ts, "end_time": end_ts, "duration_ms": 0.0,
                "args": {
                    "routing_decision_id": routing_decision_id,
                    "step_count": int(getattr(state, "step_count", 0) or 0),
                    "selected_kind": selected_kind, "selected_name": selected_name,
                    "coding_policy_profile": str(state.context.get("_coding_policy_profile") or "off"),
                    "query_excerpt": q[:220], "candidates": top,
                },
                "created_at": end_ts,
            })
            return top
        except Exception:
            return []

    async def _emit_routing_strict_eval(
        self, state: LoopState, routing_decision_id: str,
        selected_kind: str, selected_name: str, candidates_top: list,
    ) -> None:
        try:
            runtime = get_kernel_runtime()
            store = getattr(runtime, "execution_store", None) if runtime else None
            if store is None:
                return
            thr = float(os.getenv("AIPLAT_ROUTING_STRICT_MIN_SCORE", "3.0") or "3.0")
            eligible = None
            gated_top1_reason = None
            top1 = candidates_top[0] if candidates_top and isinstance(candidates_top[0], dict) else None
            if top1 is not None:
                try:
                    if str(top1.get("perm") or "") == "deny":
                        gated_top1_reason = "permission_deny"
                    elif str(top1.get("skill_kind") or "") == "executable" and str(top1.get("exec_perm") or "") == "ask":
                        gated_top1_reason = "approval_required"
                except Exception as e:
                    logging.warning(str(e), exc_info=True)
            for c in candidates_top or []:
                if not isinstance(c, dict):
                    continue
                try:
                    if str(c.get("perm") or "") == "deny":
                        continue
                    if str(c.get("skill_kind") or "") == "executable" and str(c.get("exec_perm") or "") == "ask":
                        continue
                    eligible = c
                    break
                except Exception:
                    continue
            eligible_id = str((eligible or {}).get("skill_id") or (eligible or {}).get("name") or "")
            eligible_score = float((eligible or {}).get("score") or 0.0) if eligible else None
            strict_eligible = bool(eligible_id and eligible_score is not None and float(eligible_score) >= thr)
            sel_kind = str(selected_kind or "")
            sel_name = str(selected_name or "")
            outcome = "no_eligible"
            if strict_eligible:
                if sel_kind != "skill":
                    outcome = "miss_tool" if sel_kind == "tool" else "miss_no_action"
                else:
                    outcome = "hit" if sel_name == eligible_id else "misroute"
            end_ts = time.time()
            await store.add_syscall_event({
                "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),
                "span_id": f"routing:strict:{state.context.get('_agent_id') or 'react'}:{int(getattr(state, 'step_count', 0) or 0)}",
                "parent_span_id": state.context.get("_current_step_span_id") or "",
                "run_id": state.context.get("_run_id") or state.context.get("run_id"),
                "tenant_id": state.context.get("tenant_id"),
                "kind": "routing", "name": "routing_strict_eval", "status": "eval",
                "start_time": end_ts, "end_time": end_ts, "duration_ms": 0.0,
                "args": {
                    "routing_decision_id": routing_decision_id,
                    "step_count": int(getattr(state, "step_count", 0) or 0),
                    "coding_policy_profile": str(state.context.get("_coding_policy_profile") or "off"),
                    "threshold": thr, "selected_kind": sel_kind, "selected_name": sel_name,
                    "selected_skill_id": sel_name if sel_kind == "skill" else "",
                    "eligible_top1_skill_id": eligible_id, "eligible_top1_score": eligible_score,
                    "eligible_top1_exists": bool(eligible_id), "strict_eligible": strict_eligible,
                    "strict_outcome": outcome, "gated_top1_reason": gated_top1_reason,
                },
                "created_at": end_ts,
            })
        except Exception as e:
            logging.warning(str(e), exc_info=True)

    async def _emit_routing_explain(
        self, state: LoopState, routing_decision_id: str,
        selected_kind: str, selected_name: str, candidates_top: list,
        result_status: str = "", result_error: str = "",
    ) -> None:
        if os.getenv("AIPLAT_ENABLE_ROUTING_OBSERVABILITY", "") not in ("1", "true", "yes"):
            return
        try:
            runtime = get_kernel_runtime()
            store = getattr(runtime, "execution_store", None) if runtime else None
            if store is None:
                return
            qx = ""
            try:
                msgs = state.context.get("messages") if isinstance(state.context.get("messages"), list) else []
                for m in reversed(msgs):
                    if isinstance(m, dict) and str(m.get("role") or "").lower() == "user":
                        qx = str(m.get("content") or "").strip()
                        break
            except Exception:
                qx = ""
            if not qx:
                qx = str(state.context.get("task") or "").strip()
            sel_id = str(selected_name or "")
            top1 = candidates_top[0] if candidates_top and isinstance(candidates_top[0], dict) else {}
            top1_id = str(top1.get("skill_id") or top1.get("name") or "")
            top1_score = float(top1.get("score") or 0.0) if top1 else None
            sel_rank = None; sel_score = None
            for idx, c in enumerate(candidates_top or []):
                if not isinstance(c, dict):
                    continue
                if str(c.get("skill_id") or c.get("name") or "") == sel_id:
                    sel_rank = idx
                    sel_score = float(c.get("score") or 0.0)
                    break
            gap = None
            try:
                if top1_score is not None and sel_score is not None:
                    gap = float(top1_score - sel_score)
            except Exception as e:
                logging.warning(str(e), exc_info=True)
            top1_gate = None
            try:
                if str(top1.get("perm") or "") == "deny":
                    top1_gate = "permission_deny"
                elif str(top1.get("skill_kind") or "") == "executable" and str(top1.get("exec_perm") or "") == "ask":
                    top1_gate = "approval_required"
            except Exception as e:
                logging.warning(str(e), exc_info=True)
            end_ts = time.time()
            await store.add_syscall_event({
                "trace_id": state.context.get("_trace_id") or state.context.get("trace_id"),
                "run_id": state.context.get("_run_id") or state.context.get("run_id"),
                "tenant_id": state.context.get("tenant_id"),
                "kind": "routing", "name": "routing_explain", "status": "explain",
                "start_time": end_ts, "end_time": end_ts, "duration_ms": 0.0,
                "args": {
                    "routing_decision_id": routing_decision_id,
                    "step_count": int(getattr(state, "step_count", 0) or 0),
                    "selected_kind": str(selected_kind), "selected_name": sel_id,
                    "selected_skill_id": sel_id if str(selected_kind) == "skill" else "",
                    "coding_policy_profile": str(state.context.get("_coding_policy_profile") or "off"),
                    "query_excerpt": qx[:220], "candidates_top": (candidates_top or [])[:5],
                    "top1_skill_id": top1_id, "top1_score": top1_score, "top1_gate_hint": top1_gate,
                    "selected_rank": sel_rank, "selected_score": sel_score, "score_gap": gap,
                    "result_status": str(result_status or ""), "result_error": str(result_error or ""),
                },
                "created_at": end_ts,
            })
        except Exception as e:
            logging.warning(str(e), exc_info=True)

    async def _emit_no_action(self, state: LoopState, routing_decision_id: str) -> None:
        await self._emit_routing_decision(state, routing_decision_id, "none")
        top = await self._emit_skill_candidates_snapshot(state, routing_decision_id, "none")
        await self._emit_routing_strict_eval(state, routing_decision_id, "none", "", top)
        await self._emit_routing_explain(state, routing_decision_id, "none", "", top, "no_action", "")
