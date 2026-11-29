"""兼容 re-export：实现已迁至 core.apps.digital_human.service（Phase E）。"""

from core.apps.digital_human.service.consultant_command_rate_limit import (  # noqa: F401
    check_and_record,
)

__all__ = ["check_and_record"]
