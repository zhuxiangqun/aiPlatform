"""进化回执诚实锁（附录 O）— 统一五字段缺省。

非目标：不宣称 certified/E5；不改业务状态机。
"""
from __future__ import annotations

from typing import Any, Dict, Optional


def honesty_locks(
    *,
    production_write: bool = False,
    feeds_production_routing: bool = False,
    claim_eligible: bool = False,
) -> Dict[str, bool]:
    """附录 O 五字段（缺省 false）。

    Args:
        production_write: 是否写生产。
        feeds_production_routing: 是否喂生产路由。
        claim_eligible: 是否可宣称增益。
    """
    return {
        "e5_claimed": False,
        "certified": False,
        "production_write": bool(production_write),
        "feeds_production_routing": bool(feeds_production_routing),
        "claim_eligible": bool(claim_eligible),
    }


def with_honesty_locks(
    payload: Optional[Dict[str, Any]] = None,
    *,
    production_write: bool = False,
    feeds_production_routing: bool = False,
    claim_eligible: bool = False,
) -> Dict[str, Any]:
    """把诚实锁并入回执（不覆盖已有显式字段）。

    Args:
        payload: 原回执。
        production_write: 是否写生产。
        feeds_production_routing: 是否喂生产路由。
        claim_eligible: 是否可宣称增益。
    """
    out: Dict[str, Any] = dict(payload or {})
    locks = honesty_locks(
        production_write=production_write
        if "production_write" not in out
        else bool(out.get("production_write")),
        feeds_production_routing=feeds_production_routing
        if "feeds_production_routing" not in out
        else bool(out.get("feeds_production_routing")),
        claim_eligible=claim_eligible
        if "claim_eligible" not in out
        else bool(out.get("claim_eligible")),
    )
    # 顶层字段与嵌套 locks 对齐（已有值优先）
    for k, v in locks.items():
        out.setdefault(k, v)
    nested = out.get("honesty_locks")
    if not isinstance(nested, dict):
        out["honesty_locks"] = dict(locks)
    else:
        for k, v in locks.items():
            nested.setdefault(k, v)
        out["honesty_locks"] = nested
    return out
