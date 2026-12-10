"""analyze_page Skill handler：委托 digital_human service。"""
from __future__ import annotations

from typing import Any, Dict


def run(inputs: Dict[str, Any] | None = None, **kwargs: Any) -> Dict[str, Any]:
    """执行析页。

    Args:
        inputs: 可含 page_data / question / page_map。
        **kwargs: 同名字段兜底。
    """
    from core.apps.digital_human.service.analyze_page import analyze_page_map

    data = dict(inputs or {})
    data.update({k: v for k, v in kwargs.items() if v is not None})
    return analyze_page_map(
        str(data.get("page_data") or ""),
        question=str(data.get("question") or ""),
        page_map=data.get("page_map") if isinstance(data.get("page_map"), dict) else None,
    )
