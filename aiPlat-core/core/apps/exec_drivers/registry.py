"""registry：legacy ExecDriver 目录（优先走 harness exec_backend / infra.exec）。"""

from __future__ import annotations

import logging
import warnings
from typing import Dict, List, Optional

from .base import ExecDriver

_DRIVERS: Optional[Dict[str, ExecDriver]] = None
_LEGACY_WARNED = False


def _drivers() -> Dict[str, ExecDriver]:
    """懒加载 legacy driver 单例（避免 import registry 即拉起 docker/ssh）。"""
    global _DRIVERS
    if _DRIVERS is None:
        from .docker import DockerExecDriver
        from .local import LocalExecDriver
        from .ssh import SSHExecDriver

        _DRIVERS = {
            "local": LocalExecDriver(),
            "docker": DockerExecDriver(),
            "ssh": SSHExecDriver(),
        }
    return _DRIVERS


async def get_exec_backend() -> str:
    """解析 exec backend（委托 harness，避免本模块抢先实例化 driver）。

    Returns:
        backend 标识字符串。
    """
    from core.harness.execution.exec_backend import get_exec_backend as _get

    return await _get()


def get_exec_driver(backend: str) -> ExecDriver:
    """获取 legacy exec_driver（已弃用路径）。

    Args:
        backend: backend 参数。

    Notes:
        生产请走 ``infra.exec`` / ``AIPLAT_FORBID_LEGACY_EXEC=1``。
    """
    global _LEGACY_WARNED
    if not _LEGACY_WARNED:
        _LEGACY_WARNED = True
        # 为什么：Q6 — 保留树供 security/healthcheck，但提醒调用方迁 infra.exec
        warnings.warn(
            "get_exec_driver is legacy; prefer infra.exec "
            "(AIPLAT_FORBID_LEGACY_EXEC=1 in production)",
            DeprecationWarning,
            stacklevel=2,
        )
    drivers = _drivers()
    return drivers.get(str(backend or "").strip(), drivers["local"])


def list_exec_backends() -> List[str]:
    """列出 legacy exec_backends。"""
    return list(_drivers().keys())


async def healthcheck_backends() -> Dict[str, object]:
    """对 legacy ExecDriver 做 healthcheck（诊断对照；默认面走 infra.exec）。"""
    out: Dict[str, object] = {"backends": []}
    for k, drv in _drivers().items():
        try:
            out["backends"].append(await drv.health())
        except Exception:
            # best-effort: keep output structured even on unexpected errors
            try:
                caps = drv.capabilities()
            except Exception:
                caps = {"driver_id": k}
            out["backends"].append(
                {
                    "driver_id": k,
                    "ok": False,
                    "error": "healthcheck_exception",
                    "capabilities": caps,
                }
            )
    return out
