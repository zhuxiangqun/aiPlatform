"""Compat shim — prefer ``core.apps.ops.canary`` (F2-9)."""

from core.harness.shim_deprecation import emit_shim_deprecation

emit_shim_deprecation(
    "harness.canary",
    canonical="core.apps.ops.canary",
    retire_by="2027-06-20",
)

from core.apps.ops.canary import (  # noqa: E402,F401
    change_id_for_canary,
    change_id_for_release_candidate,
    consecutive_failures_from_reports,
    is_p0_report,
    recommend_action,
    should_escalate,
)

__all__ = [
    "change_id_for_canary",
    "change_id_for_release_candidate",
    "consecutive_failures_from_reports",
    "is_p0_report",
    "should_escalate",
    "recommend_action",
]
