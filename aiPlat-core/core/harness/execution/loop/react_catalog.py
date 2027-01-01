"""ReAct tools/skills catalog description builders（从 _facade 迁出，Phase 2）。

职责：Available tools/skills 预算化清单、meta_tool pin、disclosure budget。
非目标：step 编排、dispatch、acceptance、learning。
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple


class ReActCatalogMixin:
    """ReActLoop 的 tools/skills 描述 mixin。"""

    def _build_tools_desc(self) -> Tuple[str, Dict[str, Any]]:
        """
        Build a compact tools description string with budgets.

        Why:
        - MCP / tool ecosystems can grow large; dumping full descriptions every turn is expensive.
        - Claude Code uses dynamic MCP discovery; as a first step we apply budgets + observability.
        """
        import os

        per_tool_max = int(os.getenv("AIPLAT_TOOL_DESC_PER_TOOL_MAX_CHARS", "400") or "400")
        total_max = int(os.getenv("AIPLAT_TOOLS_DESC_MAX_CHARS", "4000") or "4000")

        stats: Dict[str, Any] = {
            "per_tool_max_chars": per_tool_max,
            "total_max_chars": total_max,
            "tools_total": len(self._tools or []),
            "tools_included": 0,
            "tools_hidden": 0,
            "tools_truncated": 0,
            "chars_total": 0,
        }

        if not self._tools:
            # 空清单 = 不暴露 Tool；选 Skill/Tool 由模型看 Available * 清单自行决定。
            # 禁止写「No tools available」类占位句（会误读成拒调 Skill）。
            return "", stats

        # Ensure tool_search is always visible to the model when tools are truncated.
        # Code meta-tool: pin when deterministic intent matches (article: Turing escape hatch).
        always_include = {"tool_search"}
        try:
            from core.harness.execution.meta_tool import (
                ensure_code_meta_tool,
                meta_tool_pin_names,
                tool_names_from_tools,
            )
            _task0 = ""
            _ctx0 = {}
            if getattr(self, "_current_state", None) is not None:
                _ctx0 = self._current_state.context if isinstance(self._current_state.context, dict) else {}
                _task0 = str(_ctx0.get("task") or _ctx0.get("_user_task") or "")
            self._tools = ensure_code_meta_tool(
                list(self._tools or []),
                task=_task0,
                context=_ctx0 if isinstance(_ctx0, dict) else None,
            )
            always_include |= meta_tool_pin_names(
                tool_names_from_tools(self._tools),
                task=_task0,
                context=_ctx0 if isinstance(_ctx0, dict) else None,
            )
        except Exception:
            logging.getLogger(__name__).debug("meta_tool pin skipped", exc_info=True)
        ordered = list(self._tools)

        # PR #3: sort the tool list according to ControlProfile.tool_rank_by
        try:
            from core.harness.meta.profile_registry import get_active_profile
            rank_by = get_active_profile().tool_rank_by
            if rank_by == "success_rate":
                # sort by historical tool success rate (higher success rate first)
                def _success_score(t):
                    name = getattr(t, "name", "")
                    # get the success rate from ToolDriftDetector or from the tool itself
                    success = getattr(t, "_success_rate", None)
                    if success is None:
                        try:
                            # 为什么：get_detector 不存在；经 CoreFacade 取 get_drift_detector
                            from core.api.core_facade import get_drift_detector
                            stats = get_drift_detector().get_stats(name)
                            success = stats.get("success_rate", 0.5) if stats else 0.5
                        except Exception:
                            success = 0.5
                    return (0 if name in always_include else 1, -success, name)
                ordered.sort(key=_success_score)
            elif rank_by == "relevance":
                # sort by semantic relevance (reserved; currently falls back to static ordering)
                ordered.sort(key=lambda x: (0 if getattr(x, "name", "") in always_include else 1,
                                            str(getattr(x, "name", ""))))
            else:
                # static: keep the current order
                ordered.sort(key=lambda x: (0 if getattr(x, "name", "") in always_include else 1,
                                            str(getattr(x, "name", ""))))
        except Exception:
            # fallback: static ordering
            ordered.sort(key=lambda x: (0 if getattr(x, "name", "") in always_include else 1,
                                        str(getattr(x, "name", ""))))

        lines: List[str] = []
        for t in ordered:
            try:
                name = getattr(t, "name", None) or (t.get_name() if hasattr(t, "get_name") else str(t))
            except Exception:
                name = str(t)
            try:
                desc = getattr(t, "description", None) or (t.get_description() if hasattr(t, "get_description") else "")
            except Exception:
                desc = ""

            desc = str(desc or "")
            if per_tool_max > 0 and len(desc) > per_tool_max:
                desc = desc[: max(0, per_tool_max - 16)] + " …(truncated)"
                stats["tools_truncated"] += 1

            # Inject parameter schema so LLM knows correct parameter names
            try:
                params = getattr(getattr(t, '_config', None), 'parameters', None)
                if params and isinstance(params, dict):
                    props = params.get('properties', {})
                    required = params.get('required', [])
                    if props:
                        parts = []
                        for pn, ps in props.items():
                            pt = ps.get('type', 'any') if isinstance(ps, dict) else 'any'
                            rq = '*' if pn in required else ''
                            parts.append(f"{pn}{rq}:{pt}")
                        if parts:
                            desc = f"Params({', '.join(parts)}). {desc}"
            except Exception as e:
                logging.warning(str(e), exc_info=True)

            # MCP tools: prepend server description so Agent knows which MCP this tool belongs to
            try:
                meta = getattr(t, "metadata", {}) or {}
                srv_desc = str(meta.get("mcp_server_description", "") or "")
                if srv_desc:
                    name = f"{name} [{srv_desc}]"
            except Exception as e:
                logging.warning(str(e), exc_info=True)

            line = f"- {name}: {desc}".strip()
            projected = stats["chars_total"] + len(line) + (1 if lines else 0)
            if total_max > 0 and projected > total_max:
                stats["tools_hidden"] = stats["tools_total"] - stats["tools_included"]
                break

            lines.append(line)
            stats["tools_included"] += 1
            stats["chars_total"] = projected

        if stats["tools_hidden"]:
            lines.append(f"... ({stats['tools_hidden']} tools hidden; use tool search/narrow toolset)")

        # P1-1: dynamically highlight the 3 most relevant tools (without changing physical order; append a hint at the end)
        try:
            task = self._current_state.context.get("task", "")
            tool_names = [getattr(t, "name", str(t)) for t in (self._tools or [])]
            if task and len(tool_names) > 3:
                from core.harness.memory.compression import get_cached_embedding
                task_vec = get_cached_embedding(task)
                if task_vec is not None:
                    import numpy as np
                    tool_scores = []
                    for name in tool_names:
                        desc_vec = get_cached_embedding(str(name)[:300])
                        if desc_vec is not None:
                            score = float(np.dot(task_vec, desc_vec) / (
                                np.linalg.norm(task_vec) * np.linalg.norm(desc_vec) + 1e-8))
                            tool_scores.append((name, score))
                    top3 = sorted(tool_scores, key=lambda x: -x[1])[:3]
                    if top3:
                        names = ", ".join(f"`{name}`" for name, _ in top3)
                        lines.append(f"\n[TOOL HINT] Task may benefit from: {names}. "
                                     f"All tools remain available below.")
        except Exception:
            logging.getLogger(__name__).debug('code failed', exc_info=True)
        # Code meta-tool overlay (ephemeral; does not reorder — prompt-cache safe)
        try:
            from core.harness.execution.meta_tool import build_meta_tool_hint, tool_names_from_tools
            _ctx_m = {}
            _task_m = ""
            if getattr(self, "_current_state", None) is not None:
                _ctx_m = self._current_state.context if isinstance(self._current_state.context, dict) else {}
                _task_m = str(_ctx_m.get("task") or _ctx_m.get("_user_task") or "")
            _hint = build_meta_tool_hint(
                _task_m,
                tool_names_from_tools(self._tools),
                context=_ctx_m if isinstance(_ctx_m, dict) else None,
            )
            if _hint:
                lines.append("\n" + _hint)
                stats["meta_tool_hint"] = True
        except Exception:
            logging.getLogger(__name__).debug("meta_tool hint skipped", exc_info=True)
        return "\n".join(lines), stats

    def _build_skills_desc(self, *, context_pressure: Optional[float] = None) -> Tuple[str, Dict[str, Any]]:
        """
        Build a compact skills description string with budgets.

        Similar to OpenCode "find-skills" philosophy:
        - only expose a lightweight index (name + description)
        - for full SOP, use skill_load (on-demand)
        """
        import os

        per_skill_max = int(os.getenv("AIPLAT_SKILL_DESC_PER_SKILL_MAX_CHARS", "120") or "120")
        total_max = int(os.getenv("AIPLAT_SKILLS_DESC_MAX_CHARS", "1200") or "1200")
        default_sop_max = int(os.getenv("AIPLAT_SKILL_SOP_MAX_CHARS", "8000") or "8000")

        # P0: unified progressive disclosure budget (based on context pressure)
        try:
            from core.harness.context.skills_disclosure import compute_skills_disclosure_budget

            b = compute_skills_disclosure_budget(
                context_pressure=float(context_pressure or 0.0),
                default_per_skill_desc_max_chars=per_skill_max,
                default_skills_desc_total_max_chars=total_max,
                default_skill_sop_max_chars=default_sop_max,
            )
            per_skill_max = int(b.per_skill_desc_max_chars)
            total_max = int(b.skills_desc_total_max_chars)
            stats_policy = b.policy
            sop_hint = int(b.skill_sop_recommended_max_chars)
        except Exception:
            stats_policy = "normal"
            sop_hint = default_sop_max

        stats: Dict[str, Any] = {
            "per_skill_max_chars": per_skill_max,
            "total_max_chars": total_max,
            "disclosure_policy": stats_policy,
            "skill_sop_recommended_max_chars": sop_hint,
            "skills_total": 0,
            "skills_included": 0,
            "skills_hidden": 0,
            "skills_truncated": 0,
            "chars_total": 0,
        }

        stats["skills_total"] = len(self._skills or [])
        if not self._skills:
            return "No skills available (use skill_find to discover)", stats

        lines: List[str] = []
        # Sort skills by routing weight (learned), then alphabetically
        try:
            from core.harness.routing.skill_routing import get_skill_weight
            _get_weight = lambda s: get_skill_weight(
                str(getattr(s, 'name', None) or (getattr(s._config, 'name', '') if hasattr(s, '_config') else ''))
            )
        except Exception:
            _get_weight = lambda s: 1.0
        for skill in sorted(self._skills,
                            key=lambda s: (-_get_weight(s),
                                           str(getattr(s, 'name', getattr(getattr(s, '_config', None), 'name', '')) or ''))):
            try:
                name = getattr(skill, 'name', None) or (getattr(skill._config, 'name', '') if hasattr(skill, '_config') else '')
            except Exception:
                name = str(skill)
            name = str(name or '')
            # best-effort: hide denied skills (OpenCode behavior)
            try:
                perm_denied = False
                try:
                    from core.harness.integration import _ensure_di
                    di = _ensure_di()
                    if di:
                        r = di.resolve("SkillPermissionResolver")
                        if r and isinstance(r, dict):
                            perm_denied = r["resolve"](name) == "deny"
                except Exception:
                    logging.getLogger("harness.loop").warning("Permission resolver fallback", exc_info=True)
                if not perm_denied:
                    try:
                        from core.harness.integration import get_skill_permission_resolver
                        perm_denied = get_skill_permission_resolver()(name) == "deny"
                    except Exception:
                        logging.getLogger("harness.loop").warning("DI resolve fallback", exc_info=True)
                if perm_denied:
                    continue
            except Exception:
                logging.getLogger("harness.loop").warning("Skill enumeration best-effort", exc_info=True)
            try:
                cfg = getattr(skill, '_config', None) or (skill.get_config() if hasattr(skill, 'get_config') else None)
                from core.harness.routing.skill_routing import skill_trigger_text
                raw_desc = str(getattr(cfg, "description", "") or "")
                desc = skill_trigger_text(raw_desc)
                meta = dict(getattr(cfg, "metadata", {}) or {}) if cfg is not None else {}
                kind = str(meta.get("skill_kind") or "rule")
            except Exception:
                desc = ""
                kind = "rule"

            if per_skill_max > 0 and len(desc) > per_skill_max:
                desc = desc[: max(0, per_skill_max - 16)] + " …(truncated)"
                stats["skills_truncated"] += 1

            line = f"- {name} ({kind}): {desc}".strip()
            projected = stats["chars_total"] + len(line) + (1 if lines else 0)
            if total_max > 0 and projected > total_max:
                stats["skills_hidden"] = stats["skills_total"] - stats["skills_included"]
                break

            lines.append(line)
            stats["skills_included"] += 1
            stats["chars_total"] = projected

        if stats["skills_hidden"]:
            lines.append(f"... ({stats['skills_hidden']} skills hidden; use skill_find to search, and skill_load to load SOP)")
        # Hint (non-binding): advise an SOP budget when context is tight.
        if sop_hint and isinstance(sop_hint, int) and sop_hint > 0:
            lines.append(f"(hint) For SOP, call skill_load with max_chars≈{sop_hint}")

        return "\n".join(lines), stats
