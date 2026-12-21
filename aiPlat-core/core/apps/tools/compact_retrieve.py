"""compact_retrieve — 按锚点取回 traceable_compact 外置原文。

模型看到 ``[compacted:…]`` / ``tool=retrieve_compacted`` 时经 sys_tool_call 调用。
生产调用者：server.py ToolRegistry 注册。
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from core.apps.tools.base import BaseTool, ToolConfig, ToolResult
from core.harness.execution.traceable_compact import (
    RETRIEVE_TOOL_NAME,
    retrieve_compacted,
)

_log = logging.getLogger(__name__)

# 单次取回上限，避免把整窗再次撑爆（可 env 覆盖）
_DEFAULT_MAX_CHARS = 100_000


class RetrieveCompactedTool(BaseTool):
    """按 compact ref_id / 锚点串取回外置工具或助手正文。"""

    def __init__(self):
        """初始化工具元数据与参数 schema。"""
        super().__init__(
            ToolConfig(
                name=RETRIEVE_TOOL_NAME,
                description=(
                    "取回上下文压缩时外置的原文。当消息中出现 "
                    "[compacted:<ref_id>] 或 tool=retrieve_compacted 锚点、"
                    "且需要完整工具输出/助手正文时调用；传入 ref_id 或整段锚点串。"
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "ref_id": {
                            "type": "string",
                            "description": (
                                "store_compact_blob 的 hex digest，或完整 "
                                "[compacted:…] 锚点串"
                            ),
                        },
                        "max_chars": {
                            "type": "integer",
                            "default": _DEFAULT_MAX_CHARS,
                            "minimum": 256,
                            "maximum": 500_000,
                            "description": "返回正文最大字符数，超出截断并标注",
                        },
                    },
                    "required": ["ref_id"],
                },
                metadata={
                    "category": "context",
                    "tags": ["compact", "retrieve", "context", "ccr"],
                    "version": "1.0.0",
                },
            )
        )

    async def execute(self, params: Dict[str, Any] = None, **kwargs) -> ToolResult:
        """按 ref 取回外置正文。

        Args:
            params: 含 ref_id / 可选 max_chars。
            **kwargs: 兼容位置展开参数。
        """
        args = dict(params or {})
        args.update(kwargs)
        ref = str(args.get("ref_id") or args.get("ref") or "").strip()
        if not ref:
            return ToolResult(success=False, error="ref_id required")
        try:
            max_chars = int(args.get("max_chars") or _DEFAULT_MAX_CHARS)
        except (TypeError, ValueError):
            max_chars = _DEFAULT_MAX_CHARS
        max_chars = max(256, min(max_chars, 500_000))

        try:
            text = retrieve_compacted(ref)
        except Exception as e:
            _log.warning("retrieve_compacted tool failed: %s", str(e)[:200])
            return ToolResult(success=False, error=str(e)[:200])

        if text is None:
            return ToolResult(
                success=False,
                error="compact blob not found (expired or invalid ref_id)",
                output={"ref_id": ref, "found": False},
            )

        truncated = len(text) > max_chars
        body = text[:max_chars] if truncated else text
        return ToolResult(
            success=True,
            output={
                "ref_id": ref,
                "found": True,
                "chars": len(text),
                "truncated": truncated,
                "content": body,
            },
        )
