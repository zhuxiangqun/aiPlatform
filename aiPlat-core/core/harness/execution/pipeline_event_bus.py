"""Pipeline 执行事件总线与 SQLite 落盘（从 pipeline_engine 迁出，Phase 2）。

职责：进程内 listener + ``pipeline_events`` 表写入；供引擎 emit / REST 轮询。
非目标：编排主循环、stage 调度。
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import time
from typing import Any, List

logger = logging.getLogger(__name__)

PLATFORM_DB_PATH = os.getenv(
    "AIPLAT_PLATFORM_DB_PATH", "data/aiplat_platform.sqlite3"
)

# 为什么：缺表时勿每次刷 ERROR；一次失败后短路。
_pipeline_events_table_missing = False


def write_pipeline_event(
    run_id: str,
    event_type: str,
    node_id: str,
    state_json: str,
    elapsed: float,
    output: str,
) -> None:
    """写入 platform SQLite 的 pipeline_events（自包含，无跨层 import）。

    Args:
        run_id: 运行/项目 id。
        event_type: 事件类型。
        node_id: 节点 id。
        state_json: 状态 JSON 字符串。
        elapsed: 耗时秒。
        output: 输出摘要。
    """
    global _pipeline_events_table_missing
    if _pipeline_events_table_missing:
        return
    try:
        conn = sqlite3.connect(PLATFORM_DB_PATH)
        try:
            conn.execute(
                "INSERT INTO pipeline_events "
                "(run_id, event_type, node_id, state_json, elapsed, output, created_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (
                    str(run_id),
                    str(event_type),
                    str(node_id or ""),
                    str(state_json)[:2000000],
                    float(elapsed),
                    str(output or ""),
                    time.time(),
                ),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        msg = str(e).lower()
        if "no such table" in msg or "pipeline_events" in msg:
            _pipeline_events_table_missing = True
        logging.warning(str(e), exc_info=True)


class PipelineEventHub:
    """Pipeline 生命周期事件总线（Dify/Coze 式回调 + SQLite 真相源）。"""

    def __init__(self) -> None:
        """初始化 listener 列表。"""
        self._listeners: List[Any] = []

    def on(self, listener: Any) -> None:
        """注册 ``callable(project_id, event_type, data)``。

        Args:
            listener: 回调。
        """
        self._listeners.append(listener)

    def emit(self, project_id: str, event_type: str, data: dict) -> None:
        """通知进程内 listener，并写入 SQLite。

        Args:
            project_id: 项目/运行 id。
            event_type: 事件类型。
            data: 事件载荷（可含 state/node_id/elapsed）。
        """
        incoming = dict(data.get("state", data))
        for fn in self._listeners:
            try:
                fn(project_id, event_type, data)
            except Exception as e:
                logging.warning(str(e), exc_info=True)
        write_pipeline_event(
            run_id=project_id,
            event_type=event_type,
            node_id=str(data.get("node_id", "")),
            state_json=json.dumps(incoming, default=str),
            elapsed=float(data.get("elapsed", 0)),
            output=str(
                incoming.get(f"_stage_output_{data.get('node_id', '')}", "")
            ),
        )


_event_bus = PipelineEventHub()


def get_event_bus() -> PipelineEventHub:
    """获取全局 PipelineEventHub 单例。

    Returns:
        共享事件总线。
    """
    return _event_bus


# 兼容旧私有名
_write_pipeline_event = write_pipeline_event
_PLATFORM_DB_PATH = PLATFORM_DB_PATH
