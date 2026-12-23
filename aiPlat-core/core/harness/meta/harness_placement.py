"""Agent Harness 选型与层标签（Phase 0 存字段；Phase 1 soft-block 默认 multi）。

职责：normalize ``harness_intent``、软推荐 architecture_mode、校验 ``harness_change.layer``；
在 ``forbid_default_multi`` 时把 ``multi``/``multi_agent`` soft-block 为 ``agent``。
非目标：不自动改写生产 SKILL.md；不接自动回归晋升；不对未枚举 A3 动作 fail-open。

读序：选型手册 ``docs/architecture/plans/agent-harness-placement-manual.md``。
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("aiplat.harness_placement")

HARNESS_CHANGE_LAYERS = frozenset(
    {
        "system_prompt",
        "skill_sop",
        "skill_script",
        "knowledge",
        "memory",
        "tool",
        "workflow",
        "model_bind",
        "guardrail",
    }
)

HARNESS_CHANGE_ACTIONS = frozenset({"add", "modify", "remove", "move"})

_ISOLATION = frozenset({"need", "not_need", "unknown"})
_PARALLEL = frozenset({"serial", "parallel", "mixed"})
_DEBATE = frozenset({"yes", "no"})
_DETERMINISM = frozenset({"hard_steps", "soft_sop", "mixed"})


def normalize_harness_intent(raw: Any) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """规范化 ``harness_intent``；非法枚举落入 unknown/默认，返回 warn 列表。

    Args:
        raw: 架构/PRD 旁路字段，期望 dict；其它类型忽略。

    Returns:
        (规范化 dict 或 None, 警告列表)。Phase 0 只存不强拦。
    """
    warns: List[str] = []
    if raw is None:
        return None, warns
    if not isinstance(raw, dict):
        return None, ["harness_intent_not_object"]

    def _enum(key: str, allowed: frozenset, default: str) -> str:
        v = str(raw.get(key) or "").strip().lower()
        if not v:
            return default
        if v not in allowed:
            warns.append(f"harness_intent.{key}_invalid:{v}")
            return default
        return v

    tool_env_in = raw.get("tool_env") if isinstance(raw.get("tool_env"), dict) else {}
    split_in = (
        raw.get("content_split") if isinstance(raw.get("content_split"), dict) else {}
    )

    def _str_list(v: Any) -> List[str]:
        if not isinstance(v, list):
            return []
        return [str(x).strip() for x in v if str(x).strip()]

    out: Dict[str, Any] = {
        "context_isolation": _enum("context_isolation", _ISOLATION, "unknown"),
        "parallelism": _enum("parallelism", _PARALLEL, "serial"),
        "multi_model_debate": _enum("multi_model_debate", _DEBATE, "no"),
        "determinism": _enum("determinism", _DETERMINISM, "mixed"),
        "human_gate_points": _str_list(raw.get("human_gate_points")),
        "tool_env": {
            "has_sandbox": bool(tool_env_in.get("has_sandbox", False)),
            "need_external_share": bool(tool_env_in.get("need_external_share", False)),
        },
        "content_split": {
            "durable_sops": _str_list(split_in.get("durable_sops")),
            "volatile_docs": _str_list(split_in.get("volatile_docs")),
            "session_prefs": _str_list(split_in.get("session_prefs")),
        },
    }
    return out, warns


def soft_recommend_architecture_mode(
    intent: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """按三题规则软推荐架构模式（Phase 0：只写入 meta，不改写产物）。

    Args:
        intent: ``normalize_harness_intent`` 结果。

    Returns:
        含 ``recommended`` / ``forbid_default_multi`` / ``rationale`` 的 dict。
    """
    if not intent:
        return {
            "recommended": "single_agent_skills",
            "forbid_default_multi": False,
            "rationale": "no_harness_intent",
        }
    isolation = str(intent.get("context_isolation") or "unknown")
    parallel = str(intent.get("parallelism") or "serial")
    debate = str(intent.get("multi_model_debate") or "no")
    determinism = str(intent.get("determinism") or "mixed")

    forbid_multi = (
        debate == "no"
        and isolation in ("not_need", "unknown")
        and parallel == "serial"
    )
    if debate == "yes":
        return {
            "recommended": "multi_agent",
            "forbid_default_multi": False,
            "rationale": "multi_model_debate",
        }
    if isolation == "need" or parallel == "parallel":
        return {
            "recommended": "single_agent_with_subagents",
            "forbid_default_multi": False,
            "rationale": "context_isolation_or_parallel",
        }
    if determinism == "hard_steps":
        return {
            "recommended": "pipeline_heavy_with_skills",
            "forbid_default_multi": forbid_multi,
            "rationale": "hard_steps_prefer_pipeline",
        }
    return {
        "recommended": "single_agent_skills",
        "forbid_default_multi": forbid_multi,
        "rationale": "default_simple",
    }


def apply_harness_intent_to_architecture(
    obj: Dict[str, Any],
    meta: Dict[str, Any],
    *,
    original_architecture_mode: str = "",
) -> None:
    """就地规范化 architecture JSON 的 ``harness_intent``，并把软推荐写入 meta。

    Args:
        obj: architecture 对象。
        meta: sanitize meta（可写）。
        original_architecture_mode: sanitize 覆盖前的 mode（用于 soft-block 判定）。
    """
    if not isinstance(obj, dict) or not isinstance(meta, dict):
        return
    hi, warns = normalize_harness_intent(obj.get("harness_intent"))
    if hi is not None:
        obj["harness_intent"] = hi
        meta["harness_intent_normalized"] = True
    if warns:
        meta["harness_intent_warnings"] = list(warns)
        for w in warns:
            logger.warning("harness_intent warn: %s", w)
    rec = soft_recommend_architecture_mode(hi)
    meta["architecture_mode_soft_recommend"] = rec
    # 优先用覆盖前 mode：sanitize 常先 setdefault agent，否则永远看不到 multi
    mode_now = (
        str(original_architecture_mode or "").strip().lower()
        or str(obj.get("architecture_mode") or "").strip().lower()
    )
    if rec.get("forbid_default_multi") and mode_now in ("multi", "multi_agent"):
        # Phase 1 soft-block：无隔离+串行+无多模辩论时，禁止默认 multi → 改回 agent
        obj["architecture_mode"] = "agent"
        meta["soft_blocked_default_multi"] = True
        meta.setdefault("harness_intent_warnings", []).append(
            "forbid_default_multi_soft_blocked_to_agent"
        )
        logger.warning(
            "harness_intent: soft-blocked architecture_mode=%s → agent",
            mode_now,
        )


def validate_harness_change(
    change: Any, *, hard: bool = False
) -> Dict[str, Any]:
    """校验进化/经验回写的 ``harness_change``；默认 warn，不拒收。

    Args:
        change: 期望含 layer/action 的 dict；缺失则 warn。
        hard: True 时非法/缺失返回 ok=False（Phase 0 默认 False）。

    Returns:
        ``{ok, warnings, normalized}``。
    """
    warnings: List[str] = []
    if change is None:
        warnings.append("harness_change_missing")
        if hard:
            return {"ok": False, "warnings": warnings, "normalized": None}
        logger.warning("harness_change missing (warn-only)")
        return {"ok": True, "warnings": warnings, "normalized": None}
    if not isinstance(change, dict):
        warnings.append("harness_change_not_object")
        if hard:
            return {"ok": False, "warnings": warnings, "normalized": None}
        logger.warning("harness_change not object (warn-only)")
        return {"ok": True, "warnings": warnings, "normalized": None}

    layer = str(change.get("layer") or "").strip().lower()
    action = str(change.get("action") or "").strip().lower()
    if layer not in HARNESS_CHANGE_LAYERS:
        warnings.append(f"harness_change.layer_invalid:{layer or '(empty)'}")
    if action and action not in HARNESS_CHANGE_ACTIONS:
        warnings.append(f"harness_change.action_invalid:{action}")
    if not action:
        warnings.append("harness_change.action_missing")

    normalized = {
        "layer": layer if layer in HARNESS_CHANGE_LAYERS else "",
        "action": action if action in HARNESS_CHANGE_ACTIONS else "",
        "rationale": str(change.get("rationale") or "")[:500],
        "expected_metric": str(change.get("expected_metric") or "")[:200],
        "cache_safe": bool(change.get("cache_safe", True)),
    }
    for w in warnings:
        logger.warning("harness_change warn: %s", w)
    ok = True
    if hard and warnings:
        ok = False
    return {"ok": ok, "warnings": warnings, "normalized": normalized}


def attach_harness_change_warn(
    target: Dict[str, Any], change: Any
) -> List[str]:
    """把 ``harness_change`` 规范化结果写入 target，返回 warnings（Phase 0 warn-only）。

    Args:
        target: 经验记录或提案 payload/row。
        change: 原始 harness_change。

    Returns:
        警告列表。
    """
    result = validate_harness_change(change, hard=False)
    warnings = list(result.get("warnings") or [])
    norm = result.get("normalized")
    if norm and norm.get("layer"):
        target["harness_change"] = norm
    elif isinstance(change, dict):
        target["harness_change"] = change
    if warnings:
        target["harness_change_warnings"] = warnings
    return warnings
