"""Ops smoke runners (production self-tests) — F2-6 canonical home.

``core.harness.smoke`` shim 已于 2026-12-27 退役删除。
"""

from .autoscheduler import enqueue_autosmoke

__all__ = ["enqueue_autosmoke"]
