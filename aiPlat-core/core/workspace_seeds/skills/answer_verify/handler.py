"""answer_verify Skill handler：委托 answer_chain.run_verify_bundle。"""
from __future__ import annotations

from typing import Any, Dict


def run(inputs: Dict[str, Any] | None = None, **kwargs: Any) -> Dict[str, Any]:
    """核对草稿是否答到所问。

    Args:
        inputs: question / answer / page_data / evidence。
        **kwargs: 同名字段兜底。
    """
    from core.apps.digital_human.service.answer_chain import run_verify_bundle

    data = dict(inputs or {})
    data.update({k: v for k, v in kwargs.items() if v is not None})
    return run_verify_bundle(
        question=str(data.get("question") or ""),
        answer=str(data.get("answer") or data.get("draft") or ""),
        page_data=str(data.get("page_data") or ""),
        evidence=str(data.get("evidence") or data.get("excerpt") or ""),
    )
