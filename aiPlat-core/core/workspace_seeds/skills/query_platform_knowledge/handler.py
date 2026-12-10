"""query_platform_knowledge Skill handler。"""
from __future__ import annotations

from typing import Any, Dict


def run(inputs: Dict[str, Any] | None = None, **kwargs: Any) -> Dict[str, Any]:
    """执行受控知识查询。

    Args:
        inputs: question / page_data / domain_id / force 等。
        **kwargs: 同名字段兜底。
    """
    from core.apps.digital_human.service.query_platform_knowledge import (
        query_platform_knowledge,
    )

    data = dict(inputs or {})
    data.update({k: v for k, v in kwargs.items() if v is not None})
    return query_platform_knowledge(
        str(data.get("question") or ""),
        page_data=str(data.get("page_data") or ""),
        domain_id=str(data.get("domain_id") or ""),
        page_has_glossary=bool(data.get("page_has_glossary")),
        force=bool(data.get("force")),
    )
