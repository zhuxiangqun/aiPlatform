"""运行中 Pipeline 实例登记（HITL 解析用，从 pipeline_engine 迁出）。

职责：按 project_id 注册/查找/注销活跃 ``PipelineEngine``。
非目标：执行编排本身。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

_running_pipelines: Dict[str, Any] = {}


def get_running_pipeline(project_id: str) -> Optional[Any]:
    """查找活跃 engine（HITL 解析）。

    Args:
        project_id: 项目/运行标识。

    Returns:
        已注册的 engine，或 None。
    """
    return _running_pipelines.get(project_id)


def register_pipeline(project_id: str, engine: Any) -> None:
    """登记活跃 engine。

    Args:
        project_id: 项目/运行标识。
        engine: PipelineEngine 实例。
    """
    _running_pipelines[project_id] = engine


def unregister_pipeline(project_id: str) -> None:
    """移除已完成/失败的 engine。

    Args:
        project_id: 项目/运行标识。
    """
    _running_pipelines.pop(project_id, None)


def _clear_running_pipelines_for_tests() -> None:
    """测试用：清空登记表。"""
    _running_pipelines.clear()
