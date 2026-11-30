"""Compat shim — prefer ``core.apps.ops.deployment`` (F2-8)."""

from core.apps.ops.deployment import (  # noqa: F401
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
