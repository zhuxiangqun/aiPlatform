"""Pipeline 部署路径原语（从 pipeline_engine 迁出，Phase 2）。

职责：安全 join、agent_app 白名单解析、写文件、部署后 py_compile。
非目标：编排主循环、HITL、stage 调度。
"""

from __future__ import annotations

import glob
import logging
import os
import py_compile
import re
from typing import Any, Dict

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("pipeline_engine")


def write_deploy_file(path: str, content: str) -> None:
    """线程安全写文件（供 asyncio.to_thread 调用）。

    Args:
        path: 目标路径。
        content: 文本内容。
    """
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def safe_join(base_dir: str, file_path: str) -> str:
    """Join base_dir + file_path，拦截路径穿越。

    Args:
        base_dir: 允许的根目录。
        file_path: 相对或带前导 / 的路径。

    Returns:
        落在 base_dir 内的绝对路径。

    Raises:
        ValueError: 路径试图逃逸 base_dir。
    """
    base = os.path.realpath(base_dir)
    normalized = os.path.normpath(file_path.lstrip("/"))
    full = os.path.realpath(os.path.join(base, normalized))
    if not full.startswith(base + os.sep) and full != base:
        raise ValueError(f"path_traversal_blocked: {file_path}")
    return full


def resolve_agent_app_deploy_path(base_dir: str, file_path: str) -> str:
    """解析 agent_app 部署 FILE 路径（允许 ``AIPLAT_HOME/apps/`` 白名单）。

    Args:
        base_dir: 相对路径时的部署根。
        file_path: FILE 头中的路径。

    Returns:
        规范化后的绝对路径。

    Raises:
        ValueError: 空路径或逃逸白名单。
    """
    fp = str(file_path or "").strip()
    if not fp:
        raise ValueError("empty_file_path")
    home = get_aiplat_home()
    apps_root = os.path.realpath(os.path.join(home, "apps"))
    if fp.startswith("~/") or fp.startswith("~\\"):
        fp = os.path.expanduser(fp)
    elif fp.startswith("$HOME/") or fp.startswith("$HOME\\"):
        fp = os.path.join(home, fp[6:].lstrip("/\\"))
    m = re.match(r"^(?:\.?/)*apps/([^/]+)/(.*)$", fp.replace("\\", "/"))
    if m:
        fp = os.path.join(home, "apps", m.group(1), m.group(2))
    if os.path.isabs(fp):
        full = os.path.realpath(fp)
        if full == apps_root or full.startswith(apps_root + os.sep):
            return full
        raise ValueError(f"path_outside_apps_root: {file_path}")
    return safe_join(base_dir, fp)


def validate_deploy(deploy_dir: str, state: Dict[str, Any]) -> None:
    """部署后对生成的 .py 做 py_compile；错误写入 state。

    Args:
        deploy_dir: 部署目录。
        state: pipeline state（就地写入 ``_deploy_compile_errors``）。
    """
    errors = []
    for py_file in sorted(glob.glob(os.path.join(deploy_dir, "**/*.py"), recursive=True)):
        try:
            py_compile.compile(py_file, doraise=True)
        except py_compile.PyCompileError as e:
            errors.append(f"{os.path.relpath(py_file, deploy_dir)}: {e}")
    if errors:
        state["_deploy_compile_errors"] = errors[:20]
        logger.warning(
            "Generated code has %d compile errors (showing first %d)",
            len(errors),
            min(len(errors), 20),
        )


# 兼容旧私有名（pipeline_engine / 单测仍可能 import）
_write_file = write_deploy_file
_safe_join = safe_join
_resolve_agent_app_deploy_path = resolve_agent_app_deploy_path
_validate_deploy = validate_deploy
