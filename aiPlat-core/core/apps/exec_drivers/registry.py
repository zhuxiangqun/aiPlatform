"""registry：模块接口（legacy ExecDriver；优先 infra.exec）。"""

from __future__ import annotations

import logging
import os
import warnings
from typing import Dict, List, Optional

from core.harness.kernel.runtime import get_kernel_runtime

from .base import ExecDriver
from .docker import DockerExecDriver
from .local import LocalExecDriver
from .ssh import SSHExecDriver


_DRIVERS: Dict[str, ExecDriver] = {
    "local": LocalExecDriver(),
    "docker": DockerExecDriver(),
    "ssh": SSHExecDriver(),
}
_LEGACY_WARNED = False


async def get_exec_backend() -> str:
    """
    Resolve current exec backend.
    Priority:
    1) Env AIPLAT_EXEC_BACKEND
    2) global_settings(key="exec_backend")
    3) FORBID / production（且未 ALLOW_LEGACY）→ ``infra``（默认 OS 路径）
    4) AIPLAT_EXEC_PREFER_DOCKER → docker when available
    5) local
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
        logging.debug(str(e), exc_info=True)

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
            if await DockerExecDriver()._docker_available():
                return "docker"
            logging.warning(
                "exec_backend: PREFER_DOCKER set but docker unavailable; falling back to local"
            )
        except Exception as e:
            logging.debug("docker prefer probe failed: %s", e, exc_info=True)
    return "local"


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
    return _DRIVERS.get(str(backend or "").strip(), _DRIVERS["local"])


def list_exec_backends() -> List[str]:
    """列出 exec_backends。
    """
    return list(_DRIVERS.keys())


async def healthcheck_backends() -> Dict[str, object]:
    """healthcheck_backends。
    """
    out: Dict[str, object] = {"backends": []}
    for k, drv in _DRIVERS.items():
        try:
            out["backends"].append(await drv.health())
        except Exception:
            # best-effort: keep output structured even on unexpected errors
            try:
                caps = drv.capabilities()
            except Exception:
                caps = {"driver_id": k}
            out["backends"].append({"driver_id": k, "ok": False, "error": "healthcheck_exception", "capabilities": caps})
    return out
