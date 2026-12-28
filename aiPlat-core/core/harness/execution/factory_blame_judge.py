"""工厂测真归因 — Ollaya 独立多轴裁决（仅多责任歧义时）。

非目标：替代 true_test PASS/FAIL；无 endpoint 时调用方应回落契约启发式。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

_log = logging.getLogger(__name__)


def judge_factory_blame_owner(
    *,
    blame_by_bug: Sequence[Dict[str, Any]],
    candidate_agents: Sequence[str],
    team_stages: Optional[Sequence[Dict[str, Any]]] = None,
    artifact_fingerprints: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """多责任歧义时同步调用 Ollaya 多轴 decide 选 owner。

    Args:
        blame_by_bug: 契约归因行（含 bug_id / reason）。
        candidate_agents: 候选 agent_id（≥2）。
        team_stages: 团队阶段（用于标签）。
        artifact_fingerprints: 产物短指纹（artifact → 摘要字符串）。

    Returns:
        ``{owner_agent_id, note, primary_concern?, passable_noul?, risk_score?}``；
        失败或未配置返回 None。
    """
    cands = [str(x).strip() for x in (candidate_agents or []) if str(x).strip()]
    # 去重保序
    seen: set = set()
    uniq: List[str] = []
    for c in cands:
        if c not in seen:
            seen.add(c)
            uniq.append(c)
    if len(uniq) < 2:
        return None

    labels: Dict[str, str] = {}
    for s in team_stages or []:
        if not isinstance(s, dict):
            continue
        aid = str(s.get("agent_id") or "").strip()
        if aid in uniq:
            labels[aid] = str(s.get("agent_name") or aid)

    bug_lines: List[str] = []
    for row in list(blame_by_bug or [])[:12]:
        if not isinstance(row, dict):
            continue
        bug_lines.append(
            f"- {row.get('bug_id')}: reason={row.get('reason')} "
            f"contract_owner={row.get('owner_agent_id')}"
        )
    fp = artifact_fingerprints if isinstance(artifact_fingerprints, dict) else {}
    fp_lines = [
        f"- {k}: {str(v)[:160]}"
        for k, v in list(fp.items())[:8]
        if str(k).strip()
    ]
    # 证据分栏：与 HITL/答审同构，便于 Ollaya typed decide
    state = (
        "Factory true-test blame disambiguation (typed multi-axis).\n"
        "CANDIDATES:\n"
        + ", ".join(uniq)
        + "\nFAILURES:\n"
        + ("\n".join(bug_lines) if bug_lines else "(none)")
        + "\nARTIFACTS:\n"
        + ("\n".join(fp_lines) if fp_lines else "(none)")
    )

    try:
        from core.harness.decision_shadow import independent_decide
    except Exception:
        _log.debug("independent_decide import failed", exc_info=True)
        return None

    scored = independent_decide(
        kind="factory_blame",
        trigger="factory_blame",
        decision_state=state[:7500],
        candidates=uniq,
        candidate_labels=labels,
        query_hash=f"blame:{len(uniq)}:{len(bug_lines)}",
        timeout_ms=2500,
    )
    if not scored.get("ok"):
        _log.debug("factory blame ollaya drop=%s", scored.get("drop_reason"))
        return None
    choice = str(scored.get("shadow_choice") or "").strip()
    if choice not in uniq:
        return None
    note_bits: List[str] = []
    concern = str(scored.get("primary_concern") or "").strip()
    if concern:
        note_bits.append(f"concern={concern}")
    pn = scored.get("passable_noul")
    rs = scored.get("risk_score")
    try:
        if pn is not None:
            note_bits.append(f"passable={float(pn):.2f}")
            pn = float(pn)
        else:
            pn = None
    except (TypeError, ValueError):
        pn = None
    try:
        if rs is not None:
            note_bits.append(f"risk={float(rs):.2f}")
            rs = float(rs)
        else:
            rs = None
    except (TypeError, ValueError):
        rs = None
    conf = scored.get("confidence")
    if conf is not None:
        note_bits.append(f"confidence={conf}")
    legacy = str(
        scored.get("rationale")
        or scored.get("reason")
        or scored.get("explain")
        or ""
    ).strip()
    if legacy:
        note_bits.append(legacy)
    note = " ".join(note_bits).strip()
    out: Dict[str, Any] = {
        "owner_agent_id": choice,
        "note": note[:500],
    }
    if concern:
        out["primary_concern"] = concern
    if pn is not None:
        out["passable_noul"] = pn
    if rs is not None:
        out["risk_score"] = rs
    return out
