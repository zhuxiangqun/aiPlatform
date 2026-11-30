"""Compat shim — prefer ``core.apps.workbench`` (F2-17)."""

from core.apps.workbench import (  # noqa: F401
    RevisionTrigger,
    SpecLifecycle,
    SpecStatus,
    SpecVersion,
    get_spec_lifecycle,
)

__all__ = [
    "RevisionTrigger",
    "SpecLifecycle",
    "SpecStatus",
    "SpecVersion",
    "get_spec_lifecycle",
]
