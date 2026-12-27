"""用户工作台应用面（含 SpecLifecycle；F2-17 自 harness/models 迁入）。

``core.harness.models`` shim 已于 2026-12-27 退役删除。
平台 REST 在 ``aiPlat-platform/apps/workbench``。
"""

from .spec_lifecycle import (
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
