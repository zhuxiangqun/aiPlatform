"""Per-call BudgetLedger — OS context-budget 原语（非 stage 汇总）。

职责：在 sys_llm_generate 热路径记录 rules/memory/bus/task/completion 分桶，
并解析 route_class（local|external|unknown）；提供 §F external 中位数回执与对比。
非目标：替代 record_stage_tokens；后者仍负责 stage/run 上卷。

读序（route_class）：trace_context → adapter._aiplat_route_class → mgr.select.source → unknown。
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, MutableMapping, Optional, Sequence, Union

_log = logging.getLogger("aiplat.budget_ledger")

# ControlProfile / envelope 探针：rules_pack 取值 full|slim|off
RULES_PACK_FULL = "full"
RULES_PACK_SLIM = "slim"
RULES_PACK_OFF = "off"


@dataclass
class BudgetLedger:
    """单次 LLM 调用的 token 分桶台账。

    Args:
        route_class: local|external|unknown（选中模型 source，非 tier）。
        rules: 宪法/规则注入估算 tokens。
        memory: 记忆层估算。
        bus: ContextBus overlay 估算。
        task: 任务/SOP/工作面估算。
        completion: 输出 tokens（优先官方 usage）。
        total: 合计。
        estimated: 任一分桶为粗估时为 True。
        purpose: 选模 purpose。
        model: 模型名。
    """

    route_class: str = "unknown"
    rules: int = 0
    memory: int = 0
    bus: int = 0
    task: int = 0
    completion: int = 0
    total: int = 0
    estimated: bool = False
    purpose: str = ""
    model: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """导出 JSON 兼容字典。"""
        return asdict(self)


def _chars_to_tokens(n: int) -> int:
    return max(0, int(n) // 4)


def resolve_route_class(
    *,
    trace_context: Optional[Mapping[str, Any]] = None,
    model: Any = None,
    model_name: str = "",
) -> str:
    """解析本次调用 route_class（方案 A）。

    Args:
        trace_context: 可含已写入的 route_class。
        model: adapter；可读 _aiplat_route_class。
        model_name: 直传 adapter 时用于 mgr.select 补齐。

    Returns:
        local|external|unknown。
    """
    tc = trace_context if isinstance(trace_context, Mapping) else {}
    raw = str(tc.get("route_class") or "").strip().lower()
    if raw in ("local", "external"):
        return raw

    stamped = getattr(model, "_aiplat_route_class", None) if model is not None else None
    if stamped is not None:
        val = str(getattr(stamped, "value", stamped) or "").strip().lower()
        if val in ("local", "external"):
            return val

    name = str(model_name or "").strip()
    if not name and model is not None:
        name = str(
            getattr(model, "model_name", None)
            or getattr(model, "_model_name", None)
            or ""
        ).strip()
    if name:
        try:
            from core.harness.utils.model_injection import _get_cached_model_manager

            mgr = _get_cached_model_manager()
            info = mgr.select(model_name=name) if mgr is not None else None
            if info is not None:
                src = getattr(info, "source", None)
                val = str(getattr(src, "value", src) or "").strip().lower()
                if val in ("local", "external"):
                    return val
        except Exception:
            _log.warning("route_class mgr.select failed for %s", name, exc_info=True)

    _log.warning("route_class unresolved → unknown (model_name=%r)", name or None)
    return "unknown"


def estimate_message_buckets(
    messages: Optional[List[Any]] = None,
    *,
    inject_mode: str = "",
) -> Dict[str, int]:
    """按角色粗分 rules/task（无独立 memory/bus 标记时归 task）。

    Args:
        messages: chat messages。
        inject_mode: full|slim|off，仅写入元数据侧估算权重。

    Returns:
        rules/memory/bus/task 整数 tokens。
    """
    rules = memory = bus = task = 0
    for m in messages or []:
        if isinstance(m, Mapping):
            role = str(m.get("role") or "")
            content = str(m.get("content") or "")
        else:
            role = str(getattr(m, "role", "") or "")
            content = str(getattr(m, "content", "") or "")
        tok = _chars_to_tokens(len(content))
        low = content[:80].lower()
        if role == "system" and (
            "claude.md" in low or "[soul.md]" in low or "常驻仅核心" in content[:120]
        ):
            rules += tok
        elif "context_bus" in low or "[bus]" in low:
            bus += tok
        elif "episodic" in low or "semantic" in low or "memory" in low:
            memory += tok
        else:
            task += tok
    if inject_mode == "off":
        rules = 0
    return {"rules": rules, "memory": memory, "bus": bus, "task": task}


def record_budget_ledger(
    trace_context: Optional[MutableMapping[str, Any]],
    ledger: BudgetLedger,
) -> BudgetLedger:
    """写入 per-call Ledger，并上卷到 trace_context 的 run 级列表。

    Args:
        trace_context: 可变上下文；可空（则仅返回 ledger）。
        ledger: 本次台账。

    Returns:
        同一 ledger（total 已填）。
    """
    if ledger.total <= 0:
        ledger.total = (
            int(ledger.rules)
            + int(ledger.memory)
            + int(ledger.bus)
            + int(ledger.task)
            + int(ledger.completion)
        )
    if not isinstance(trace_context, MutableMapping):
        return ledger
    trace_context["budget_ledger"] = ledger.to_dict()
    hist = trace_context.get("budget_ledgers")
    if not isinstance(hist, list):
        hist = []
        trace_context["budget_ledgers"] = hist
    hist.append(ledger.to_dict())
    # 按 route_class 上卷 external/local 合计，供 §F 基线
    roll = trace_context.get("budget_rollups")
    if not isinstance(roll, dict):
        roll = {}
        trace_context["budget_rollups"] = roll
    rc = ledger.route_class if ledger.route_class in ("local", "external") else "unknown"
    prev = int(roll.get(rc) or 0)
    roll[rc] = prev + int(ledger.total or 0)
    # §F 软基线：对本 run 已记录的 external 单次 total 求中位数（可复算）
    ext_samples = [
        int(h.get("total") or 0)
        for h in hist
        if isinstance(h, Mapping) and str(h.get("route_class") or "") == "external"
    ]
    roll["external_median"] = median_external_tokens(ext_samples)
    return ledger


def cost_fuse_pause(
    state: Optional[MutableMapping[str, Any]],
    *,
    used: Optional[int] = None,
    budget: Optional[int] = None,
    reason: str = "cost_fuse",
) -> bool:
    """超预算时 pause（不裁剪宪法），返回是否触发熔断。

    Args:
        state: pipeline state；写入 phase=paused。
        used: 已用 tokens；默认读 state._stage_tokens_used / tokens_used。
        budget: 上限；默认读 tokens_budget。
        reason: pause 原因标记。

    Returns:
        True 表示已 pause。
    """
    if not isinstance(state, MutableMapping):
        return False
    if used is None:
        used = int(state.get("_stage_tokens_used") or state.get("tokens_used") or 0)
    if budget is None:
        budget = int(state.get("tokens_budget") or 0)
    used = int(used or 0)
    budget = int(budget or 0)
    if budget <= 0 or used < budget:
        return False
    state["phase"] = "paused"
    state["cost_fuse_pause"] = True
    state["pause_reason"] = reason
    state["_cost_fuse"] = {
        "used": used,
        "budget": budget,
        "reason": reason,
    }
    _log.warning("cost_fuse_pause: used=%s budget=%s reason=%s", used, budget, reason)
    return True


def median_external_tokens(samples: List[int]) -> int:
    """§F 基线：N 次全量重建的 external tokens 中位数（软目标用，非合入硬门）。

    Args:
        samples: 各次 run 的 route_class=external 合计 tokens。

    Returns:
        中位数（空列表为 0）。
    """
    vals = sorted(int(x) for x in (samples or []) if int(x) >= 0)
    if not vals:
        return 0
    mid = len(vals) // 2
    if len(vals) % 2:
        return vals[mid]
    return (vals[mid - 1] + vals[mid]) // 2


def sum_external_tokens_from_stage_map(stage_tokens: Any) -> int:
    """从 persist 的 ``stage_tokens`` 合计 ``route_external``（§F 可复算）。

    同阶段别名键（prd/canvas_node_1/pm_agent）常镜像同一 ``route_external``；
    按 (route_external, tokens, prompt, completion) 去重后再加，避免虚高。

    Args:
        stage_tokens: ``state["stage_tokens"]`` 或 ``tokens_json`` 解析结果。

    Returns:
        external 合计；无字段则为 0（历史 ``tokens_used`` 不可冒充）。
    """
    if not isinstance(stage_tokens, Mapping):
        return 0
    seen: set = set()
    total = 0
    for entry in stage_tokens.values():
        if not isinstance(entry, Mapping):
            continue
        ext = int(entry.get("route_external") or 0)
        if ext <= 0:
            continue
        sig = (
            ext,
            int(entry.get("tokens") or 0),
            int(entry.get("prompt") or 0),
            int(entry.get("completion") or 0),
        )
        if sig in seen:
            continue
        seen.add(sig)
        total += ext
    return total


def external_tokens_from_run_state(state: Any) -> int:
    """从单次 pipeline run state 取 external tokens（优先 rollups）。

    Args:
        state: pipeline state 或含 ``budget_rollups`` / ``stage_tokens`` 的 dict。

    Returns:
        该次全量重建的 external 合计；无法判定则为 0。
    """
    if not isinstance(state, Mapping):
        return 0
    roll = state.get("budget_rollups")
    if isinstance(roll, Mapping) and roll.get("external") is not None:
        try:
            return max(0, int(roll.get("external") or 0))
        except (TypeError, ValueError):
            _log.debug("budget_rollups.external not int; fall back to stage_tokens", exc_info=True)
    return sum_external_tokens_from_stage_map(state.get("stage_tokens"))


def build_external_baseline_receipt(
    samples: Sequence[Union[int, Mapping[str, Any]]],
    *,
    label: str = "baseline",
    team_id: str = "default",
    force_full_rebuild: bool = True,
    meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """构造 §F 可复算回执（中位数软基线，非合入硬门）。

    Args:
        samples: 各次 run 的 external 合计，或含 ``external_tokens``/``run_id`` 的 dict。
        label: 回执标签（如 before/after）。
        team_id: 团队配置 id。
        force_full_rebuild: 是否声明强制全量重建口径。
        meta: 附加元数据（项目名等）。

    Returns:
        可 JSON 落盘的回执 dict。
    """
    run_rows: List[Dict[str, Any]] = []
    vals: List[int] = []
    for i, s in enumerate(samples or []):
        if isinstance(s, Mapping):
            try:
                n = int(s.get("external_tokens", s.get("external", 0)) or 0)
            except (TypeError, ValueError):
                n = 0
            row = {
                "index": i + 1,
                "external_tokens": max(0, n),
                "run_id": str(s.get("run_id") or ""),
            }
        else:
            try:
                n = int(s or 0)
            except (TypeError, ValueError):
                n = 0
            row = {"index": i + 1, "external_tokens": max(0, n), "run_id": ""}
        run_rows.append(row)
        vals.append(int(row["external_tokens"]))
    receipt: Dict[str, Any] = {
        "schema": "os_external_token_baseline.v1",
        "label": str(label or "baseline"),
        "team_id": str(team_id or "default"),
        "force_full_rebuild": bool(force_full_rebuild),
        "n": len(vals),
        "samples": vals,
        "runs": run_rows,
        "baseline_external_tokens": median_external_tokens(vals),
        "soft_target_only": True,
        "note": "§F soft baseline; historical tokens_used=0 is not a valid sample",
    }
    if meta:
        receipt["meta"] = dict(meta)
    return receipt


def compare_external_baselines(
    baseline: Mapping[str, Any],
    after: Mapping[str, Any],
) -> Dict[str, Any]:
    """对比 before/after 回执，计算 external 降幅（软目标报告用）。

    Args:
        baseline: ``build_external_baseline_receipt`` 产出（改前）。
        after: 改后同口径回执。

    Returns:
        含 ratio / pct_drop 的对比 dict；基线为 0 时 ratio=None。
    """
    b = int(baseline.get("baseline_external_tokens") or 0) if isinstance(baseline, Mapping) else 0
    a = int(after.get("baseline_external_tokens") or 0) if isinstance(after, Mapping) else 0
    ratio: Optional[float] = None
    pct_drop: Optional[float] = None
    if b > 0:
        ratio = round(a / b, 4)
        pct_drop = round((1.0 - ratio) * 100.0, 2)
    return {
        "schema": "os_external_token_compare.v1",
        "baseline_external_tokens": b,
        "after_external_tokens": a,
        "ratio_after_over_baseline": ratio,
        "pct_drop": pct_drop,
        "meets_p0_p1_50pct": bool(b > 0 and a / b <= 0.5),
        "soft_target_only": True,
    }


def rollup_ledger_to_stage_tokens(
    state: MutableMapping[str, Any],
    ledger: BudgetLedger,
    *,
    stage_key: str = "",
    also_keys: Optional[List[str]] = None,
) -> None:
    """把 per-call Ledger 上卷到 record_stage_tokens。

    Args:
        state: pipeline state。
        ledger: 本次台账。
        stage_key: 阶段键。
        also_keys: 额外镜像键（工厂页按 artifact/id 查找）。
    """
    try:
        from core.harness.execution.pipeline_stage import record_stage_tokens

        prompt = int(ledger.rules) + int(ledger.memory) + int(ledger.bus) + int(ledger.task)
        record_stage_tokens(
            state,
            int(ledger.total or 0),
            stage_key=stage_key,
            model=ledger.model,
            prompt=prompt,
            completion=int(ledger.completion or 0),
            estimated=bool(ledger.estimated),
            also_keys=list(also_keys or []),
        )
        bucket = state.get("stage_tokens")
        if isinstance(bucket, dict):
            key = str(stage_key or "_current").strip() or "_current"
            entry = bucket.get(key)
            if isinstance(entry, dict):
                entry["route_class"] = ledger.route_class
                rc_key = f"route_{ledger.route_class}"
                entry[rc_key] = int(entry.get(rc_key) or 0) + int(ledger.total or 0)
                # 别名键同步 route_*，否则 skill 有 external、id 镜像无字段
                for ak in list(also_keys or []):
                    t = str(ak or "").strip()
                    if not t or t == key:
                        continue
                    other = bucket.get(t)
                    if isinstance(other, dict):
                        other["route_class"] = entry.get("route_class")
                        other[rc_key] = entry.get(rc_key)
                        if entry.get("model") and not other.get("model"):
                            other["model"] = entry["model"]
                    else:
                        bucket[t] = dict(entry)
        # §F：同步 run 级 budget_rollups.external 合计（中位数在跨 N run 回执上算）
        roll = state.get("budget_rollups")
        if not isinstance(roll, dict):
            roll = {}
            state["budget_rollups"] = roll
        rc = ledger.route_class if ledger.route_class in ("local", "external") else "unknown"
        roll[rc] = int(roll.get(rc) or 0) + int(ledger.total or 0)
    except Exception:
        _log.debug("rollup_ledger_to_stage_tokens failed", exc_info=True)
