"""数据集分区守卫（Neg-PL / EV07）— 搜索不得读 holdout/regression。

非目标：不替代正式 ACL；不宣称 partition 已认证冻结。
"""
from __future__ import annotations

from typing import Any, Dict, FrozenSet

# 搜索/选型允许的分区
_SEARCH_OK: FrozenSet[str] = frozenset({"tune", "validate", "train", "dev"})
# 仅确认/回归门可用
_CONFIRM_ONLY: FrozenSet[str] = frozenset({"holdout", "regression", "test", "prod"})


def assert_partition_role(
    *,
    partition: str,
    role: str = "search",
) -> Dict[str, Any]:
    """校验分区用途：search 不得触碰 holdout/regression。

    Args:
        partition: 分区名。
        role: ``search`` | ``confirm`` | ``regression_gate``。
    """
    part = str(partition or "").strip().lower()
    r = str(role or "search").strip().lower()
    if not part:
        return {"ok": False, "code": "evo.partition_leak", "reason": "partition_empty"}
    if r in ("search", "optimize", "rank"):
        if part in _CONFIRM_ONLY:
            return {
                "ok": False,
                "code": "evo.partition_leak",
                "reason": f"search_must_not_use_{part}",
                "partition": part,
                "role": r,
            }
        if part not in _SEARCH_OK:
            # 未知分区：保守拒绝，避免静默泄漏
            return {
                "ok": False,
                "code": "evo.partition_leak",
                "reason": f"unknown_search_partition:{part}",
                "partition": part,
                "role": r,
            }
        return {"ok": True, "partition": part, "role": r}
    if r in ("confirm", "holdout", "regression_gate", "gate"):
        if part in _SEARCH_OK and r == "confirm":
            # confirm 用 validate 不算泄漏，但标记非 holdout
            return {
                "ok": True,
                "partition": part,
                "role": r,
                "note": "confirm_on_search_partition",
            }
        return {"ok": True, "partition": part, "role": r}
    return {"ok": False, "code": "evo.partition_leak", "reason": f"unknown_role:{r}"}


def guarded_surrogate_fitness(
    genes: Dict[str, Any],
    genome: Dict[str, Any],
    *,
    partition: str = "validate",
    role: str = "search",
) -> Dict[str, Any]:
    """带 Neg-PL 守卫的代理适应度；泄漏时返回 fail-closed 回执。

    Args:
        genes: 基因。
        genome: Genome 对象。
        partition: 分区。
        role: 用途角色。
    """
    gate = assert_partition_role(partition=partition, role=role)
    if not gate.get("ok"):
        return {
            "ok": False,
            "quality": 0.0,
            "error": gate.get("code") or "evo.partition_leak",
            "reason": gate.get("reason"),
            "partition": partition,
            "partition_leak": True,
            "e5_claimed": False,
        }
    from core.harness.evo_compute.de_es import surrogate_fitness

    fit = surrogate_fitness(genes, genome, partition=partition)
    if isinstance(fit, dict):
        fit = dict(fit)
        fit["partition_leak"] = False
        fit.setdefault("ok", True)
    return fit
