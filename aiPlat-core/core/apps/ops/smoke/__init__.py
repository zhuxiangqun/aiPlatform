"""Ops smoke runners (production self-tests) — F2-6 canonical home.

Harness ``core.harness.smoke`` remains a thin re-export shim.
"""

from .autoscheduler import enqueue_autosmoke

__all__ = ["enqueue_autosmoke"]
