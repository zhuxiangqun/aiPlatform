"""平台统一独立裁决入口（Ollaya typed decide）。

非目标：不是评审 Agent / 自由文本 Skill；不替代主生成。
消费方（小朱答审、工厂 HITL L1、blame…）只换 ``kind`` + ``decision_state``。
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, List, Mapping, Optional, Sequence


def independent_decide(
    *,
    kind: str,
    decision_state: str,
    trigger: str = "",
    candidates: Optional[Sequence[str]] = None,
    candidate_labels: Optional[Mapping[str, Any]] = None,
    options: Optional[Sequence[str]] = None,
    query_hash: str = "",
    timeout_ms: Optional[int] = None,
    extra: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """同步调用 Ollaya ``/api/decide`` 做第三方裁决（不依赖影子采样开关）。

    Args:
        kind: 题型包 id（如 ``answer_audit_tri_state`` / ``factory_hitl_prereview``）。
        decision_state: 证据文本（已脱敏/截断由调用方负责）。
        trigger: 可选触发名；默认与 kind 相同。
        candidates: choice 候选（工厂预审/blame 等）。
        candidate_labels: 候选说明。
        options: 审计三态等选项列表。
        query_hash: 可选去重/追踪键。
        timeout_ms: 覆盖配置超时；``None`` 用 YAML/env。
        extra: 透传到 score payload 的附加字段（须已是安全字段）。

    Returns:
        ``DecisionClient.score`` 结果：``ok`` + ``shadow_choice`` / 校准量，
        或 ``ok=False`` + ``drop_reason``（如 ``endpoint_empty``）。
    """
    kind_s = str(kind or "").strip()
    state_s = str(decision_state or "").strip()
    if not kind_s:
        return {"ok": False, "drop_reason": "kind_empty"}
    if not state_s:
        return {"ok": False, "drop_reason": "state_empty"}

    try:
        from core.harness.decision_shadow.client import DecisionClient
        from core.harness.decision_shadow.config import load_decision_shadow_config
    except Exception:
        return {"ok": False, "drop_reason": "decision_shadow_unavailable"}

    cfg = load_decision_shadow_config()
    if not (cfg.endpoint or "").strip():
        return {"ok": False, "drop_reason": "endpoint_empty"}

    judge_cfg = replace(cfg, enabled=True, sample_rate=1.0)
    if timeout_ms is not None:
        try:
            tm = int(timeout_ms)
        except (TypeError, ValueError):
            tm = None
        if tm is not None:
            judge_cfg = replace(
                judge_cfg, timeout_ms=max(200, min(tm, 30000))
            )

    payload: Dict[str, Any] = {
        "kind": kind_s,
        "trigger": str(trigger or kind_s).strip() or kind_s,
        "decision_state": state_s[:8000],
        "query_hash": str(query_hash or "").strip(),
    }
    if candidates is not None:
        payload["candidates"] = _as_str_list(candidates)
    if isinstance(candidate_labels, Mapping):
        payload["candidate_labels"] = dict(candidate_labels)
    if options is not None:
        payload["options"] = _as_str_list(options)
    if isinstance(extra, Mapping):
        for k, v in extra.items():
            key = str(k or "").strip()
            if not key or key in payload:
                continue
            payload[key] = v

    return DecisionClient(judge_cfg).score(payload)


def _as_str_list(value: Any) -> List[str]:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return [str(x).strip() for x in value if str(x).strip()]
    return []
