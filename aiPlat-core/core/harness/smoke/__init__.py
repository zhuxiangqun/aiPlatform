"""Compat shim — prefer ``core.apps.ops.smoke`` (F2-6)."""

from core.harness.shim_deprecation import emit_shim_deprecation

emit_shim_deprecation(
    "harness.smoke",
    canonical="core.apps.ops.smoke",
    retire_by="2027-06-20",
)

from core.apps.ops.smoke import enqueue_autosmoke  # noqa: E402

__all__ = ["enqueue_autosmoke"]
