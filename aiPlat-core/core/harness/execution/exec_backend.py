"""Exec backend 解析（Q6）— 默认路径不实例化 legacy ExecDriver。

职责：解析 ``AIPLAT_EXEC_BACKEND`` / store / FORBID·production → ``infra``。
非目标：不删除 ``apps/exec_drivers``；``get_exec_driver`` 仍在 registry（ALLOW 旁路）。

读序：env → execution_store global_settings → FORBID/production → PREFER_DOCKER 探针 → local。
"""

from __future__ import annotations

import logging
import os
from core.harness.kernel.runtime import get_kernel_runtime

_log = logging.getLogger("aiplat.exec_backend")


async def get_exec_backend() -> str:
    """解析当前 exec backend 名（不加载 Local/Docker/SSH driver 单例）。

    Returns:
        backend 标识字符串（如 ``infra`` / ``local`` / ``docker`` / ``ssh``）。
    """
    raw = (os.getenv("AIPLAT_EXEC_BACKEND") or "").strip()
    if raw:
        return raw
    try:
        rt = get_kernel_runtime()
        store = getattr(rt, "execution_store", None) if rt else None
        if store is not None:
            s = await store.get_global_setting(key="exec_backend")
            v = (s or {}).get("value") if isinstance(s, dict) else None
            if isinstance(v, dict) and v.get("backend"):
                return str(v.get("backend"))
            if isinstance(v, str) and v:
                return str(v)
    except Exception as e:
        _log.debug("exec_backend store lookup failed: %s", e, exc_info=True)

    profile = (os.getenv("AIPLAT_PROFILE") or "").strip().lower()
    forbid_legacy = (os.getenv("AIPLAT_FORBID_LEGACY_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    allow_legacy = (os.getenv("AIPLAT_ALLOW_LEGACY_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    # 为什么：生产与 FORBID 不得被 ALLOW 推翻；未显式 backend 时宣称 infra
    if forbid_legacy or profile == "production":
        allow_legacy = False
    if (forbid_legacy or profile == "production") and not allow_legacy:
        return "infra"

    prefer_docker = (os.getenv("AIPLAT_EXEC_PREFER_DOCKER") or "").lower() in (
        "1",
        "true",
        "yes",
        "y",
    )
    if prefer_docker:
        try:
            # 为什么：PREFER_DOCKER 探针用 importlib，避免生产面直 import *ExecDriver（§91g）
            import importlib

            _docker_mod = importlib.import_module("core.apps.exec_drivers.docker")
            _docker_cls = getattr(_docker_mod, "DockerExecDriver")
            if await _docker_cls()._docker_available():
                return "docker"
            _log.warning(
                "exec_backend: PREFER_DOCKER set but docker unavailable; falling back to local"
            )
        except Exception as e:
            _log.debug("docker prefer probe failed: %s", e, exc_info=True)
    return "local"
