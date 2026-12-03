"""Q6：get_exec_backend 住在 harness；FORBID 时宣称 infra 且不经 registry 抢加载。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_harness_get_exec_backend_infra_when_forbid(monkeypatch):
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.delenv("AIPLAT_ALLOW_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)

    from core.harness.execution.exec_backend import get_exec_backend

    assert await get_exec_backend() == "infra"


@pytest.mark.asyncio
async def test_facade_get_exec_backend_uses_harness(monkeypatch):
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.delenv("AIPLAT_ALLOW_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)

    from core.api.core_facade import get_exec_backend

    assert await get_exec_backend() == "infra"


def test_registry_import_does_not_eager_load_drivers(monkeypatch):
    """import registry 后 _DRIVERS 仍为 None，直至 get_exec_driver。"""
    import importlib

    import core.apps.exec_drivers.registry as reg

    importlib.reload(reg)
    assert reg._DRIVERS is None
    with pytest.warns(DeprecationWarning):
        drv = reg.get_exec_driver("local")
    assert drv is not None
    assert reg._DRIVERS is not None
    assert "local" in reg._DRIVERS
