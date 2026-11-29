"""兼容 re-export：实现已迁至 core.apps.digital_human.service（Phase E）。

禁止在本文件再写业务；删除本 shim 前须确认无生产 import harness 路径。
"""

from core.apps.digital_human.service.consultant_command_dispatch import (  # noqa: F401
    DispatchContext,
    dispatch,
    load_commands,
    normalize_utterance,
    resolve_command_id,
    try_dispatch_utterance,
)

__all__ = [
    "DispatchContext",
    "dispatch",
    "load_commands",
    "normalize_utterance",
    "resolve_command_id",
    "try_dispatch_utterance",
]
