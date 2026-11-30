"""Ops canary policy helpers — F2-9 canonical home (was ``core.harness.canary``).

Harness ``core.harness.canary`` remains thin re-export shims.
Distinct from ``core.apps.ops.deployment.canary`` (SkillRouter rollout).
"""

from .escalation import (
    change_id_for_canary,
    change_id_for_release_candidate,
    consecutive_failures_from_reports,
    is_p0_report,
    should_escalate,
)
from .recommendation import recommend_action

__all__ = [
    "change_id_for_canary",
    "change_id_for_release_candidate",
    "consecutive_failures_from_reports",
    "is_p0_report",
    "should_escalate",
    "recommend_action",
]
