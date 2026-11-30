"""Compat shim — prefer ``core.apps.ops.smoke`` (F2-6)."""

from core.apps.ops.smoke import enqueue_autosmoke

__all__ = ["enqueue_autosmoke"]
