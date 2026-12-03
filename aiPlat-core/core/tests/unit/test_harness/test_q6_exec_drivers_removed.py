"""Q6：apps/exec_drivers 树已删除；legacy healthcheck 空 backends。"""

from __future__ import annotations

import importlib.util

import pytest


def test_exec_drivers_package_gone():
    for name in ("core.apps.exec_drivers", "core.apps.exec_drivers.registry"):
        try:
            assert importlib.util.find_spec(name) is None
        except ModuleNotFoundError:
            pass


@pytest.mark.asyncio
async def test_healthcheck_legacy_returns_removed():
    from core.api.facades.security_facade import healthcheck_legacy_exec_backends

    out = await healthcheck_legacy_exec_backends()
    assert out.get("legacy_removed") is True
    assert out.get("backends") == []


@pytest.mark.asyncio
async def test_prefer_docker_uses_cli_probe(monkeypatch):
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.delenv("AIPLAT_FORBID_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)
    monkeypatch.setenv("AIPLAT_EXEC_PREFER_DOCKER", "1")
    monkeypatch.setattr(
        "core.harness.execution.exec_backend.shutil.which",
        lambda _name: "/usr/bin/docker",
    )
    from core.harness.execution.exec_backend import get_exec_backend

    assert await get_exec_backend() == "docker"
