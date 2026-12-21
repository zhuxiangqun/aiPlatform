"""Compat shim — prefer ``core.apps.ops.deployment`` (F2-8)."""

from core.harness.shim_deprecation import emit_shim_deprecation

emit_shim_deprecation(
    "harness.deployment",
    canonical="core.apps.ops.deployment",
    retire_by="2027-06-20",
)

from core.apps.ops.deployment import (  # noqa: E402,F401
    BuildResult,
    DeployEngine,
    DeployResult,
    GitPusher,
    PushResult,
    SkillRouter,
    get_deploy_engine,
    get_skill_router,
)

__all__ = [
    "SkillRouter",
    "get_skill_router",
    "DeployEngine",
    "DeployResult",
    "get_deploy_engine",
    "GitPusher",
    "PushResult",
    "BuildResult",
]
