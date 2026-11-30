"""Compat shim — prefer ``core.apps.ops.smoke.e2e`` (F2-6)."""

from core.apps.ops.smoke.e2e import run_smoke_e2e  # noqa: F401

__all__ = ["run_smoke_e2e"]
