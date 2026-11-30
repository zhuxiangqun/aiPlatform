"""Compat shim — prefer ``core.apps.agents`` for KPI/Strategy (F2-13)."""

from core.apps.agents.kpi_agent import KPIAgent, get_kpi_agent
from core.apps.agents.strategy_agent import StrategyAgent, get_strategy_agent

__all__ = ["KPIAgent", "get_kpi_agent", "StrategyAgent", "get_strategy_agent"]
