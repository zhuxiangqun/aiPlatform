"""Q6-forbid-embedded-override-min：production/FORBID 下拒绝静默 embedded。"""

from __future__ import annotations

import pytest


def test_production_overrides_embedded_env(monkeypatch):
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.delenv("AIPLAT_FORBID_LEGACY_EXEC", raising=False)
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "embedded")
    monkeypatch.delenv("AIPLAT_ALLOW_EMBEDDED_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_SSH_HOST", raising=False)
    monkeypatch.delenv("AIPLAT_EXEC_FIXTURE", raising=False)

    from core.harness.execution.exec_adapter import default_exec_backend

    assert default_exec_backend() == "remote_stub"


def test_forbid_overrides_local_env(monkeypatch):
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "local")
    monkeypatch.delenv("AIPLAT_ALLOW_EMBEDDED_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_SSH_HOST", raising=False)

    from core.harness.execution.exec_adapter import default_exec_backend

    assert default_exec_backend() == "remote_stub"


def test_allow_embedded_escape_hatch(monkeypatch):
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "embedded")
    monkeypatch.setenv("AIPLAT_ALLOW_EMBEDDED_EXEC", "1")

    from core.harness.execution.exec_adapter import default_exec_backend

    assert default_exec_backend() == "embedded"


@pytest.mark.asyncio
async def test_get_exec_backend_overrides_embedded_env(monkeypatch):
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "embedded")
    monkeypatch.delenv("AIPLAT_ALLOW_EMBEDDED_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_FORBID_LEGACY_EXEC", raising=False)

    from core.harness.execution.exec_backend import get_exec_backend

    assert await get_exec_backend() == "infra"
