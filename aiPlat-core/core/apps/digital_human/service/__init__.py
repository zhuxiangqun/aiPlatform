"""小朱无 HTTP 业务：平台答法规则、进化口令薄 dispatch。"""

from core.apps.digital_human.service.page_guides import try_answer_from_page_guides
from core.apps.digital_human.service.consultant_command_dispatch import (
    DispatchContext,
    dispatch,
    load_commands,
    resolve_command_id,
    try_dispatch_utterance,
)

__all__ = [
    "try_answer_from_page_guides",
    "DispatchContext",
    "dispatch",
    "load_commands",
    "resolve_command_id",
    "try_dispatch_utterance",
]
