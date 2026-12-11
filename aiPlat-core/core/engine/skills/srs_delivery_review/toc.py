"""Step1 结构地图：程序扫描标题/附录/FR/Q 等。"""
from __future__ import annotations

from typing import Any, Dict, List, Set

# 章类 → 探测针
_SECTION_NEEDLES = {
    "scope": ("范围", "目标", "本期", "一期"),
    "actors": ("角色", "用户画像", "客户类型", "甲方"),
    "functional": ("功能需求", "FR-", "### FR"),
    "acceptance": ("验收", "成功标准", "效标"),
    "open_questions": ("开放问题", "Q-", "待确认"),
    "delivery_plan": ("交付计划", "附录 F", "里程碑门禁", "里程碑"),
    "compliance": ("合规", "附录 E", "数据主权", "白标"),
    "trace": ("追溯矩阵", "附录 C"),
}


def build_toc_map(text: str) -> Dict[str, Any]:
    """扫描正文，估计结构置信度与已证明章节。

    Args:
        text: 需求全文。

    Returns:
        toc_confidence / toc_basis / proves / hits。
    """
    raw = text or ""
    hits: Dict[str, List[str]] = {}
    proves: Set[str] = set()
    for sid, needles in _SECTION_NEEDLES.items():
        found = [n for n in needles if n in raw]
        if found:
            hits[sid] = found
            if sid in ("scope", "actors", "functional", "acceptance", "open_questions"):
                proves.add(sid)
            if sid == "delivery_plan":
                proves.add("delivery_plan")

    n_core = sum(1 for k in ("scope", "functional", "acceptance") if k in proves)
    n_hits = len(hits)
    # 粗置信：核心三章齐 → 高；有若干章标题 → 中；否则低
    if n_core >= 3 and n_hits >= 4:
        conf = 0.85
        basis = f"检出核心三章+多节标题 hits={n_hits}"
    elif n_core >= 2:
        conf = 0.65
        basis = f"检出核心章 {n_core}/3 hits={n_hits}"
    elif n_hits >= 2:
        conf = 0.45
        basis = f"仅部分标题 hits={n_hits}"
    else:
        conf = 0.2
        basis = "结构信号稀少"

    return {
        "toc_confidence": conf,
        "toc_basis": basis[:200],
        "proves": sorted(proves),
        "hits": {k: v[:3] for k, v in hits.items()},
        "has_delivery_plan_signal": "delivery_plan" in hits,
    }
