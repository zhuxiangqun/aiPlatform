"""[deprecated] 交付前需求审阅 — 已迁核至 ``srs_delivery_review`` Skill。

运行时全部转调 Skill handler；请新代码直接：
``from core.engine.skills.srs_delivery_review.handler import review_requirement_for_delivery``
或经 CoreFacade ``review_fde_requirement_for_delivery``。
"""
from __future__ import annotations

import warnings
from typing import Any, Dict

from core.engine.skills.srs_delivery_review.excerpt import (  # noqa: F401 — 兼容旧 import
    prepare_requirement_review_excerpt as _prepare_excerpt_impl,
)
from core.engine.skills.srs_delivery_review.handler import (
    requirement_text_sha256,
    review_requirement_for_delivery as _skill_review,
)
from core.engine.skills.srs_delivery_review.normalize import (  # noqa: F401
    normalize_requirement_review,
)


def prepare_requirement_review_excerpt(text: str, max_chars=None, *, depth: str = "standard"):
    """兼容旧签名：仅返回抽样字符串。

    Args:
        text: 正文。
        max_chars: 上限。
        depth: 深度。
    """
    excerpt, _meta = _prepare_excerpt_impl(text, max_chars, depth=depth)
    return excerpt


async def review_requirement_for_delivery(
    *,
    requirement_text: str,
    customer_namespace: str = "",
    title: str = "",
    depth: str = "standard",
) -> Dict[str, Any]:
    """转调 srs_delivery_review Skill（deprecated 壳）。

    Args:
        requirement_text: 需求正文。
        customer_namespace: 命名空间。
        title: 标题。
        depth: standard|deep。
    """
    warnings.warn(
        "core.apps.fde.service.requirement_review is deprecated; "
        "use srs_delivery_review skill / review_fde_requirement_for_delivery",
        DeprecationWarning,
        stacklevel=2,
    )
    return await _skill_review(
        requirement_text=requirement_text,
        customer_namespace=customer_namespace,
        title=title,
        depth=depth,
    )


__all__ = [
    "normalize_requirement_review",
    "prepare_requirement_review_excerpt",
    "requirement_text_sha256",
    "review_requirement_for_delivery",
]
