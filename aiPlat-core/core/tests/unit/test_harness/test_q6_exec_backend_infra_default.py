"""Q6：FORBID/production 下 get_exec_backend 默认宣称 infra。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_get_exec_backend_infra_when_forbid(monkeypatch):
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    monkeypatch.delenv("AIPLAT_ALLOW_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)

    from core.harness.execution.exec_backend import get_exec_backend

    assert await get_exec_backend() == "infra"


@pytest.mark.asyncio
async def test_get_exec_backend_infra_when_production(monkeypatch):
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_ALLOW_LEGACY_EXEC", "1")  # 不得推翻
    monkeypatch.delenv("AIPLAT_FORBID_LEGACY_EXEC", raising=False)

    from core.harness.execution.exec_backend import get_exec_backend

    assert await get_exec_backend() == "infra"


@pytest.mark.asyncio
async def test_get_exec_backend_env_wins(monkeypatch):
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "local")
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")

    from core.harness.execution.exec_backend import get_exec_backend

    assert await get_exec_backend() == "local"


@pytest.mark.asyncio
async def test_registry_get_exec_backend_delegates(monkeypatch):
    """compat：registry.get_exec_backend 仍委托 harness。"""
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    monkeypatch.delenv("AIPLAT_ALLOW_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)

    from core.apps.exec_drivers.registry import get_exec_backend

    assert await get_exec_backend() == "infra"
