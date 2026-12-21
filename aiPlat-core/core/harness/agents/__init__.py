"""Compat shim — prefer ``core.apps.agents`` for KPI/Strategy (F2-13)."""

from core.harness.shim_deprecation import emit_shim_deprecation

emit_shim_deprecation(
    "harness.agents",
    canonical="core.apps.agents",
    retire_by="2027-06-20",
)

from core.apps.agents.kpi_agent import KPIAgent, get_kpi_agent  # noqa: E402
from core.apps.agents.strategy_agent import StrategyAgent, get_strategy_agent  # noqa: E402

__all__ = ["KPIAgent", "get_kpi_agent", "StrategyAgent", "get_strategy_agent"]
