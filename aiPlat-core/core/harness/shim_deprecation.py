"""Harness 薄 shim 退役告警（Phase 2）。

职责：在 compat shim 被 import 时发出 DeprecationWarning，指向 canonical 模块。
非目标：删除 shim、阻断 import；告警可用环境变量关闭。
"""

from __future__ import annotations

import os
import warnings
from typing import Set

_warned: Set[str] = set()


def shim_deprecation_warn_enabled() -> bool:
    """是否发出 shim 退役告警。

    Returns:
        默认 True；``AIPLAT_SHIM_DEPRECATION_WARN`` 为 0/false/off 时关闭。
    """
    raw = os.getenv("AIPLAT_SHIM_DEPRECATION_WARN", "1")
    return str(raw).strip().lower() not in ("0", "false", "no", "off", "")


def emit_shim_deprecation(
    shim_id: str,
    *,
    canonical: str,
    retire_by: str = "2027-06-20",
) -> None:
    """对每个 shim_id 至多告警一次。

    Args:
        shim_id: 登记表中的 id（如 ``harness.document``）。
        canonical: 应改用的模块路径。
        retire_by: 规划退役日（YYYY-MM-DD）。
    """
    if not shim_deprecation_warn_enabled():
        return
    if shim_id in _warned:
        return
    _warned.add(shim_id)
    # 为什么：F2 迁出后 shim 易永久滞留；warn 推动切到 apps 路径，不在此硬删以免外仓插件断裂。
    warnings.warn(
        f"{shim_id} is a thin compat shim; prefer `{canonical}` "
        f"(planned retire_by={retire_by}; see docs/harness/shim_retire_registry.yaml).",
        DeprecationWarning,
        stacklevel=3,
    )


def _reset_shim_deprecation_for_tests() -> None:
    """测试用：清空已告警集合。"""
    _warned.clear()
