"""analyze_page Skill handler：委托 digital_human service。"""
from __future__ import annotations

from typing import Any, Dict


def run(inputs: Dict[str, Any] | None = None, **kwargs: Any) -> Dict[str, Any]:
    """执行析页。

    Args:
        inputs: 可含 page_data / question / page_map。
        **kwargs: 同名字段兜底。
    """
    from core.apps.digital_human.service.analyze_page import (
        analyze_page_map,
        format_page_analysis_for_prompt,
    )

    data = dict(inputs or {})
    data.update({k: v for k, v in kwargs.items() if v is not None})
    analysis = analyze_page_map(
        str(data.get("page_data") or ""),
        question=str(data.get("question") or ""),
        page_map=data.get("page_map") if isinstance(data.get("page_map"), dict) else None,
    )
    # 为什么：禁止把整份 JSON 当用户可见答文；Agent/用户只应见短文本
    text = format_page_analysis_for_prompt(analysis)
    if not isinstance(analysis, dict):
        return {"text": text or "析页失败", "ok": False}
    # text 置顶；结构化字段进 analysis，避免 Observation 被整包 dump 成答文
    return {
        "text": text,
        "ok": bool(analysis.get("ok")),
        "honesty": analysis.get("honesty") or "",
        "summary": analysis.get("summary") or "",
        "analysis": analysis,
    }
