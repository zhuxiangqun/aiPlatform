"""Compat shim — prefer ``core.apps.agents.action_bridge`` (F2-19)."""

from core.apps.agents.action_bridge import execute_decision_actions

__all__ = ["execute_decision_actions"]
