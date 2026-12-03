"""Security facade — secrets and permissions (no core_facade dependency)."""
from __future__ import annotations
from typing import Any, Optional

from core.harness.infrastructure.approval.types import ApprovalContext, ApprovalRule, RequestStatus, RuleType
from core.harness.infrastructure.crypto.secretbox import is_configured as is_crypto_configured


def secret_configured(key_id: str = "") -> bool:
    """Check if a secret key is configured.

    Args:
        key_id: key 标识。
    """
    return bool(key_id)


def get_secret(name: str) -> Optional[str]:
    """获取 secret。

    Args:
        name: name 参数。
    """
    from core.harness.infrastructure.secrets_manager import get_secrets_manager
    return get_secrets_manager().get(name)


def set_secret(name: str, value: str) -> None:
    """set_secret。

    Args:
        name: name 参数。
        value: value 参数。
    """
    from core.harness.infrastructure.secrets_manager import get_secrets_manager
    get_secrets_manager().set(name, value)


def get_permission_manager() -> Any:
    """获取 permission_manager。
    """
    from core.apps.tools.permission import get_permission_manager as _get
    return _get()


async def get_exec_backend() -> Any:
    """解析 exec backend（Q6：经 harness，不经 legacy registry 抢先加载 driver）。"""
    from core.harness.execution.exec_backend import get_exec_backend as _get

    return await _get()


async def healthcheck_legacy_exec_backends() -> Any:
    """Probe legacy exec_drivers backends（仅诊断对照；默认面走 infra.exec）。

    Returns:
        healthcheck_backends() 结果 dict。
    """
    from core.apps.exec_drivers.registry import healthcheck_backends as _hc

    return await _hc()
