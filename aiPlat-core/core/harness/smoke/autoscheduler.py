"""Compat shim — prefer ``core.apps.ops.smoke.autoscheduler`` (F2-6)."""

from core.apps.ops.smoke.autoscheduler import (  # noqa: F401
    _default_agent_model,
    enqueue_autosmoke,
)

__all__ = ["enqueue_autosmoke", "_default_agent_model"]
