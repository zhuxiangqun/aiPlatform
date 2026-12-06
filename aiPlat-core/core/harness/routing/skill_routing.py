"""
Skill 路由（候选生成/可解释打分）

用途：
- 为“技能选择/候选解释/回放调参”提供一个可复用的实现
- 目前主要用于：
  1) 在 sys_skill_call 侧记录 candidates 事件（可观测）
  2) 后续可扩展为：路由器/策略器/离线评估器
"""

from __future__ import annotations
import logging

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set
import re


@dataclass(frozen=True)
class SkillCandidate:
    """SkillCandidate。"""
    skill_id: str
    name: str
    scope: str  # engine | workspace | unknown
    score: float
    overlap: List[str]


def extract_query_text(params: Dict[str, Any]) -> str:
    """best-effort：从参数中提取“用户问题/指令”文本。

    Args:
        params: params 参数。
    """
    p = params or {}
    for k in ("prompt", "query", "text", "input", "question", "instruction"):
        v = p.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    for _, v in p.items():
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def skill_trigger_text(description: str) -> str:
    """Opening sentence used for wake matching. Procedure text after it stays out.

    Args:
        description: description 参数。
    """
    text = (description or "").strip()
    if not text:
        return ""
    line = text.splitlines()[0].strip()
    for sep in ("。", ". ", "；", "; "):
        idx = line.find(sep)
        if idx > 0:
            line = line[:idx]
            break
    return line[:80]


def skill_catalog_entry(name: str, stub: str) -> str:
    """One catalog line: skill name plus the opening sentence only.

    Args:
        name: name 参数。
        stub: stub 参数。
    """
    label = (name or "").strip() or "skill"
    raw = (stub or "").strip()
    prefix = f"{label}:"
    desc = raw[len(prefix):].strip() if raw.lower().startswith(prefix.lower()) else raw
    trigger = skill_trigger_text(desc) or label
    return f"{label}: {trigger}"


def procedural_memory_block(query: str, skills: Sequence[Dict[str, Any]], *, limit: int = 5) -> str:
    """Hot skills whose opening sentence overlaps the ask. Unrelated stubs stay out.

    Args:
        query: 查询。
        skills: skills 参数。
        limit: 返回条数上限。
    """
    q = tokenize(query or "")
    if not q:
        return ""
    lines: List[str] = []
    cap = max(1, int(limit))
    for item in skills or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        trigger = skill_trigger_text(str(item.get("stub") or "")) or name
        if not (q & tokenize(f"{name} {trigger}")):
            continue
        rate = item.get("pass_rate")
        rate_bit = f" (pass_rate={float(rate):.0%})" if isinstance(rate, (int, float)) else ""
        lines.append(f"- {name}{rate_bit}: {trigger}")
        if len(lines) >= cap:
            break
    if not lines:
        return ""
    return "\n".join(
        [
            "[Procedural Memory] High-confidence reuse patterns:",
            *lines,
            "→ Use sys_skill_call to load full SOP when needed.",
        ]
    )


def tokenize(text: str) -> Set[str]:
    """轻量分词：英文按空格；中文做 bigram（best-effort）。

    Args:
        text: text 参数。
    """
    s0 = _norm(text)
    if not s0:
        return set()
    toks: Set[str] = set()
    for w in s0.split():
        if len(w) >= 2:
            toks.add(w)
    for seg in re.findall(r"[\u4e00-\u9fff]{2,}", s0):
        for i in range(0, max(0, len(seg) - 1)):
            toks.add(seg[i : i + 2])
    return toks


def compute_skill_candidates(
    *,
    query_text: str,
    skills: Sequence[Dict[str, Any]],
    top_k: int = 8,
) -> List[SkillCandidate]:
    """基于 query_text 与 skill 的 (name/开头一句描述/trigger_conditions/keywords) overlap 生成候选列表。

    Args:
        query_text: query_text 参数。
        skills: skills 参数。
        top_k: top_k 参数。
    """
    qt = tokenize(query_text)
    if not qt:
        return []

    out: List[SkillCandidate] = []
    for s in skills or []:
        try:
            # invocation_mode=user / auto_trigger_allowed=false → 不进自动候选
            inv = str(s.get("invocation_mode") or "").strip().lower()
            ata = s.get("auto_trigger_allowed")
            if inv == "user" or ata is False:
                continue
            sid = str(s.get("skill_id") or s.get("id") or "").strip()
            name = str(s.get("name") or "").strip()
            scope = str(s.get("scope") or "unknown").strip().lower() or "unknown"
            desc = skill_trigger_text(str(s.get("description") or ""))
            tc = s.get("trigger_conditions") or s.get("trigger_keywords") or []
            kw = s.get("keywords") if isinstance(s.get("keywords"), dict) else {}

            tc_s = " ".join([str(x) for x in (tc or [])])
            kw_s = " ".join(
                [str(x) for x in (kw.get("objects") or [])]
                + [str(x) for x in (kw.get("actions") or [])]
                + [str(x) for x in (kw.get("constraints") or [])]
            )
            blob = " ".join([name, desc, tc_s, kw_s]).strip()
            st = tokenize(blob)
            inter = qt & st
            if not inter:
                continue

            score = float(len(inter))
            # 触发短语精确包含加权（轻量）
            for t in (tc or [])[:10]:
                tt = str(t or "").strip()
                if tt and tt in query_text:
                    score += 3.0
                    break

            out.append(
                SkillCandidate(
                    skill_id=sid or name,
                    name=name or sid,
                    scope=scope,
                    score=score,
                    overlap=sorted(list(inter))[:12],
                )
            )
        except Exception:
            continue

    out.sort(key=lambda x: float(x.score), reverse=True)
    return out[: max(1, int(top_k or 8))]


def _norm(s: str) -> str:
    s0 = str(s or "").lower().strip()
    s0 = re.sub(r"[\s\-\._/]+", " ", s0)
    s0 = re.sub(r"[^\w\u4e00-\u9fff ]+", "", s0)
    return s0.strip()


# ── Routing weight learning (P1: feedback loop) ──
# Default weight = 1.0 (neutral). Higher = skill should be preferred.
# Adjusted by apply_learned_weights() based on strict_eval metrics.
# Bounded by _MAX_SKILL_WEIGHTS: skill names come from the registry (bounded),
# but the cap also guards against arbitrary keys from callers.
# 神经层：落盘 ~/.aiplat/routing/skill_weights.json，避免重启丢失 /routing/learn 结果。
_MAX_SKILL_WEIGHTS = 512

_skill_weights: Dict[str, float] = {}
_weights_hydrated: bool = False


def _weights_persist_enabled() -> bool:
    """是否持久化技能路由权重（默认开）。"""
    import os

    return os.getenv("AIPLAT_SKILL_WEIGHT_PERSIST", "true").lower() not in (
        "0",
        "false",
        "no",
    )


def _weights_path():
    """权重 JSON 路径。"""
    from pathlib import Path

    from core.utils.paths import get_aiplat_home

    d = Path(get_aiplat_home()) / "routing"
    d.mkdir(parents=True, exist_ok=True)
    return d / "skill_weights.json"


def _hydrate_weights() -> None:
    """首次读取时从盘加载权重（幂等）。"""
    global _weights_hydrated
    if _weights_hydrated:
        return
    _weights_hydrated = True
    if not _weights_persist_enabled():
        return
    try:
        import json

        p = _weights_path()
        if not p.exists():
            return
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return
        for name, w in data.items():
            n = str(name or "").strip()
            if not n:
                continue
            try:
                _bounded_weight_write(n, float(w), persist=False)
            except (TypeError, ValueError):
                continue
    except Exception:
        logging.getLogger(__name__).debug("skill weight hydrate skipped", exc_info=True)


def _persist_weights() -> None:
    """将当前权重写入盘（best-effort）。"""
    if not _weights_persist_enabled():
        return
    try:
        import json

        p = _weights_path()
        payload = {k: round(float(v), 4) for k, v in sorted(_skill_weights.items())}
        p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        logging.getLogger(__name__).debug("skill weight persist skipped", exc_info=True)


def _bounded_weight_write(skill_name: str, weight: float, *, persist: bool = True) -> None:
    """写入内存权重并可选落盘。

    Args:
        skill_name: 技能名。
        weight: 权重。
        persist: 是否同步落盘（hydrate 时为 False）。
    """
    _skill_weights[skill_name] = weight
    if len(_skill_weights) > _MAX_SKILL_WEIGHTS:
        for name in sorted(_skill_weights)[: len(_skill_weights) - _MAX_SKILL_WEIGHTS]:
            _skill_weights.pop(name, None)
    if persist:
        _persist_weights()


def get_skill_weight(skill_name: str) -> float:
    """Get the learned routing weight for a skill. Default 1.0.

    Args:
        skill_name: skill_name 参数。
    """
    _hydrate_weights()
    return _skill_weights.get(skill_name, 1.0)


def set_skill_weight(skill_name: str, weight: float) -> None:
    """Set the learned routing weight for a skill. Clamped to [0.1, 5.0].

    Args:
        skill_name: skill_name 参数。
        weight: weight 参数。
    """
    _hydrate_weights()
    _bounded_weight_write(skill_name, max(0.1, min(5.0, weight)))


def apply_learned_weights() -> Dict[str, Any]:
    """分析 routing strict_eval 并调整 per-skill 权重，结果落盘。

    Logic:
    - For each skill, compute hit_rate = hits / (hits + misroutes + misses)
    - If hit_rate >= 0.80: boost weight slightly (+5% per call)
    - If hit_rate < 0.50: reduce weight (-10% per call)
    - Otherwise: gradually drift toward 1.0 (neutral)
    - Weights are clamped to [0.1, 5.0]

    Returns:
        可观测摘要 dict。
    """
    _hydrate_weights()
    try:
        from core.services.execution_store import get_execution_store
        store = get_execution_store()
        # Query strict_eval events from last 7 days
        import time
        cutoff = time.time() - 7 * 86400
        
        # Use sync SQLite query to avoid async complexity
        db_path = getattr(getattr(store, '_config', None), 'db_path', None)
        if not db_path:
            return {"applied": False, "reason": "no_db_path"}
        
        import sqlite3
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        
        rows = conn.execute(
            "SELECT args_json FROM syscall_events"
            " WHERE kind='routing' AND name='routing_strict_eval'"
            " AND created_at > ?"
            " AND args_json IS NOT NULL",
            (cutoff,)
        ).fetchall()
        conn.close()
        
        if not rows:
            return {"applied": True, "message": "no_strict_eval_events", "weights": dict(_skill_weights)}
        
        # Aggregate per-skill outcomes
        import json
        stats: Dict[str, Dict[str, int]] = {}
        for row in rows:
            try:
                args = json.loads(row["args_json"])
                sname = str(args.get("selected_name") or "")
                outcome = str(args.get("strict_outcome") or "")
                top1 = str(args.get("eligible_top1") or "")
                
                if sname and sname not in stats:
                    stats[sname] = {"hits": 0, "misses": 0, "misroutes": 0}
                if top1 and top1 not in stats:
                    stats[top1] = {"hits": 0, "misses": 0, "misroutes": 0}
                
                if outcome == "hit" and sname:
                    stats[sname]["hits"] = stats.get(sname, {}).get("hits", 0) + 1
                elif outcome == "misroute" and sname:
                    stats[sname]["misroutes"] = stats.get(sname, {}).get("misroutes", 0) + 1
                elif outcome == "miss_tool" and top1:
                    stats[top1]["misses"] = stats.get(top1, {}).get("misses", 0) + 1
            except Exception as e:
                logging.debug(str(e), exc_info=True)
        
        # Adjust weights based on hit_rate
        adjusted: Dict[str, float] = {}
        for sname, st in stats.items():
            total = st.get("hits", 0) + st.get("misroutes", 0) + st.get("misses", 0)
            if total < 3:
                continue  # not enough data
            
            hit_rate = st.get("hits", 0) / max(1, total)
            current = get_skill_weight(sname)
            
            if hit_rate >= 0.80:
                # Boost: add proportional bonus, capped at +10% per round
                new_weight = min(5.0, current + (hit_rate - 0.80) * 0.25)
            elif hit_rate < 0.50:
                # Reduce: stronger penalty for very poor skills
                new_weight = max(0.1, current - (0.50 - hit_rate) * 0.5)
            else:
                # Middle ground: drift toward 1.0
                drift = (1.0 - current) * 0.1
                new_weight = current + drift
            
            new_weight = round(new_weight, 2)
            if abs(new_weight - current) > 0.01:
                set_skill_weight(sname, new_weight)
                adjusted[sname] = new_weight
        
        return {
            "applied": True,
            "adjusted": adjusted,
            "total_skills_analyzed": len(stats),
            "weights": dict(_skill_weights),
        }
    except Exception as e:
        return {"applied": False, "reason": str(e)}


def get_all_weights() -> Dict[str, float]:
    """Get all learned routing weights (copy)."""
    _hydrate_weights()
    return dict(_skill_weights)


# ═══════════════════════════════════════════════════════════════
# SECI I→S: Canary feedback → KnowledgeAtom (Phase 3)
# ═══════════════════════════════════════════════════════════════

def report_canary_to_seci(
    skill_name: str,
    success: bool,
    *,
    metrics: Dict[str, Any] = None,
    user_feedback: str = "",
) -> Dict[str, Any]:
    """Feed Canary execution results into the SECI knowledge cycle.

    Called after a Canary/A-B test completes. Writes a KnowledgeAtom
    so future executions benefit from the outcome.

    Args:
        skill_name: the skill being tested
        success: whether the Canary test passed
        metrics: optional performance metrics
        user_feedback: optional user-provided feedback text

    Returns:
        {atom_id, success, error (if any)}
    """
    try:
        from core.harness.knowledge.seci_engine import get_seci_engine
        engine = get_seci_engine()
        result = engine.internal_to_socialize(
            skill_name,
            canary_result={
                "success": success,
                "metrics": metrics or {},
                "user_feedback": user_feedback,
            },
        )
        return {"atom_id": result.get("atom_id", ""), "success": True}
    except Exception as e:
        import logging
        logging.getLogger(__name__).debug(
            "SECI I→S: Canary report failed for skill '%s': %s", skill_name, str(e)
        )
        return {"atom_id": "", "success": False, "error": str(e)[:200]}

