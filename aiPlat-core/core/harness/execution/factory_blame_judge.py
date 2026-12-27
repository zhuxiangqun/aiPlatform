"""工厂测真归因 — Ollaya 独立裁决（仅多责任歧义时）。

非目标：替代 true_test PASS/FAIL；无 endpoint 时调用方应回落契约启发式。
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import Any, Dict, List, Optional, Sequence

_log = logging.getLogger(__name__)


def judge_factory_blame_owner(
    *,
    blame_by_bug: Sequence[Dict[str, Any]],
    candidate_agents: Sequence[str],
    team_stages: Optional[Sequence[Dict[str, Any]]] = None,
    artifact_fingerprints: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """多责任歧义时同步调用 Ollaya ``/api/decide`` 选一个 owner。

    Args:
        blame_by_bug: 契约归因行（含 bug_id / reason）。
        candidate_agents: 候选 agent_id（≥2）。
        team_stages: 团队阶段（用于标签）。
        artifact_fingerprints: 产物短指纹（artifact → 摘要字符串）。

    Returns:
        ``{owner_agent_id, note}``；失败或未配置返回 None。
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

    try:
        from core.harness.decision_shadow.client import DecisionClient
        from core.harness.decision_shadow.config import load_decision_shadow_config
    except Exception:
        _log.debug("DecisionClient import failed", exc_info=True)
        return None

    cfg = load_decision_shadow_config()
    if not (cfg.endpoint or "").strip():
        return None
    # 主路径裁决：临时 enabled，不依赖影子采样开关
    judge_cfg = replace(cfg, enabled=True, sample_rate=1.0)
    # 工厂判责允许稍长超时（默认影子 200ms 过短）
    timeout = max(int(getattr(judge_cfg, "timeout_ms", 0) or 0), 2500)
    judge_cfg = replace(judge_cfg, timeout_ms=timeout)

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
    state = (
        "Factory true-test blame disambiguation.\n"
        "Pick ONE responsible stage agent_id from candidates. "
        "Use failure evidence only; do not invent facts.\n"
        f"Candidates: {', '.join(uniq)}\n"
        "Bugs:\n"
        + ("\n".join(bug_lines) if bug_lines else "(none)")
        + "\nArtifacts:\n"
        + ("\n".join(fp_lines) if fp_lines else "(none)")
    )

    client = DecisionClient(judge_cfg)
    payload = {
        "kind": "factory_blame",
        "trigger": "factory_blame",
        "candidates": uniq,
        "candidate_labels": labels,
        "decision_state": state[:7500],
        "query_hash": f"blame:{len(uniq)}:{len(bug_lines)}",
    }
    scored = client.score(payload)
    if not scored.get("ok"):
        _log.debug("factory blame ollaya drop=%s", scored.get("drop_reason"))
        return None
    choice = str(scored.get("shadow_choice") or "").strip()
    if choice not in uniq:
        return None
    note = str(
        scored.get("rationale")
        or scored.get("reason")
        or scored.get("explain")
        or ""
    ).strip()
    return {"owner_agent_id": choice, "note": note[:500]}
