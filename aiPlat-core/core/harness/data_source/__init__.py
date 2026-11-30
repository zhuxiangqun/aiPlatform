"""Compat shim — prefer ``core.apps.agents.realtime_context`` (F2-18)."""

from core.apps.agents.realtime_context import fetch_realtime_context

__all__ = ["fetch_realtime_context"]
