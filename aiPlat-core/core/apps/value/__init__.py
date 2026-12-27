"""价值计量应用面（F2-15 canonical；原 ``core.harness.finance``）。

``core.harness.finance`` shim 已于 2026-12-27 退役删除。
平台 REST 在 ``aiPlat-platform/apps/value``；本包为无 HTTP 的业务逻辑。
"""

from .value_calculator import (
    BusinessGoal,
    BusinessGoalTracker,
    MonthlyValueReport,
    ValueCalculator,
    ValueEvent,
    get_value_calculator,
)

__all__ = [
    "BusinessGoal",
    "BusinessGoalTracker",
    "MonthlyValueReport",
    "ValueCalculator",
    "ValueEvent",
    "get_value_calculator",
]
