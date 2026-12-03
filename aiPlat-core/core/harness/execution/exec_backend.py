"""Exec backend 解析（Q6）— 默认路径不依赖 ``apps/exec_drivers``。

职责：解析 ``AIPLAT_EXEC_BACKEND`` / store / FORBID·production → ``infra``。
非目标：不实例化已删除的 legacy ExecDriver；PREFER_DOCKER 仅 CLI 探针。

读序：env → execution_store global_settings → FORBID/production → PREFER_DOCKER 探针 → local。
"""

from __future__ import annotations

import logging
import os
import shutil
from core.harness.kernel.runtime import get_kernel_runtime

_log = logging.getLogger("aiplat.exec_backend")


async def get_exec_backend() -> str:
    """解析当前 exec backend 名（不加载 legacy ExecDriver）。

    Returns:
        backend 标识字符串（如 ``infra`` / ``local`` / ``docker`` / ``ssh``）。
        生产 / FORBID 下 ``embedded``/``local`` 视为未设置并回落 ``infra``
        （除非 ``AIPLAT_ALLOW_EMBEDDED_EXEC``）。
    """
    profile = (os.getenv("AIPLAT_PROFILE") or "").strip().lower()
    forbid_legacy = (os.getenv("AIPLAT_FORBID_LEGACY_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    allow_embedded = (os.getenv("AIPLAT_ALLOW_EMBEDDED_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    raw = (os.getenv("AIPLAT_EXEC_BACKEND") or "").strip()
    # 为什么：与 default_exec_backend 对齐——生产不得因 env=embedded 宣称本地手
    if raw and not (
        (forbid_legacy or profile == "production")
        and not allow_embedded
        and raw.lower() in {"embedded", "local"}
    ):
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
        # 为什么：legacy DockerExecDriver 已删；仅用 docker CLI 是否在 PATH 作 prefer 探针
        if shutil.which("docker"):
            return "docker"
        _log.warning(
            "exec_backend: PREFER_DOCKER set but docker CLI unavailable; falling back to local"
        )
    return "local"
