"""AdapterManager.test_connection — 禁止假绿连通成功。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.management.adapter_manager import AdapterInfo, AdapterManager


def _adapter(**kwargs: Any) -> AdapterInfo:
    now = datetime.now(timezone.utc)
    base = dict(
        id="adapter-ut1",
        name="ut",
        provider="openai",
        description="",
        status="active",
        api_key="sk-test",
        api_base_url="https://api.example.com/v1",
        created_at=now,
        updated_at=now,
        models=[{"name": "gpt-test", "enabled": True}],
    )
    base.update(kwargs)
    return AdapterInfo(**base)


@pytest.mark.asyncio
async def test_missing_adapter_not_success():
    mgr = AdapterManager()
    out = await mgr.test_connection("nope")
    assert out["success"] is False
    assert out.get("available") is False


@pytest.mark.asyncio
async def test_missing_base_url_refuses_fake_success():
    mgr = AdapterManager()
    a = _adapter(api_base_url="", provider="OpenAI", models=[])
    mgr._adapters[a.id] = a
    out = await mgr.test_connection(a.id)
    assert out["success"] is False
    assert out.get("error") == "api_base_url_required"


@pytest.mark.asyncio
async def test_chat_ping_success():
    mgr = AdapterManager()
    a = _adapter()
    mgr._adapters[a.id] = a

    fake_llm = MagicMock()
    fake_llm.validate_connection = AsyncMock(return_value=True)

    with patch(
        "infra.llm.factory.create_llm_client", return_value=MagicMock()
    ), patch(
        "core.harness.infrastructure.infra_llm_adapter.InfraLLMAdapter",
        return_value=fake_llm,
    ):
        out = await mgr.test_connection(a.id)
    assert out["success"] is True
    assert out.get("probe") == "chat_ping"
    assert out.get("model") == "gpt-test"
    assert "latency_ms" in out


@pytest.mark.asyncio
async def test_chat_ping_failure_not_fake_green():
    mgr = AdapterManager()
    a = _adapter()
    mgr._adapters[a.id] = a

    fake_llm = MagicMock()
    fake_llm.validate_connection = AsyncMock(return_value=False)

    with patch(
        "infra.llm.factory.create_llm_client", return_value=MagicMock()
    ), patch(
        "core.harness.infrastructure.infra_llm_adapter.InfraLLMAdapter",
        return_value=fake_llm,
    ):
        out = await mgr.test_connection(a.id)
    assert out["success"] is False
    assert out.get("error") == "validate_connection_failed"


@pytest.mark.asyncio
async def test_models_probe_when_no_model():
    mgr = AdapterManager()
    a = _adapter(models=[])
    mgr._adapters[a.id] = a

    with patch.object(
        AdapterManager,
        "_probe_http_endpoint",
        return_value={"ok": True, "url": "https://api.example.com/v1/models", "http_status": 200},
    ):
        out = await mgr.test_connection(a.id)
    assert out["success"] is True
    assert out.get("probe") == "models"


@pytest.mark.asyncio
async def test_models_probe_failure():
    mgr = AdapterManager()
    a = _adapter(models=[])
    mgr._adapters[a.id] = a

    with patch.object(
        AdapterManager,
        "_probe_http_endpoint",
        return_value={"ok": False, "error": "unreachable"},
    ):
        out = await mgr.test_connection(a.id)
    assert out["success"] is False
    assert out.get("error") == "probe_failed"


def test_probe_http_rejects_non_http():
    out = AdapterManager._probe_http_endpoint("ftp://x", "")
    assert out["ok"] is False


@pytest.mark.asyncio
async def test_models_probe_auth_failure_surfaces():
    """401 from models probe must not report success (Onboarding 禁假绿)."""
    mgr = AdapterManager()
    a = _adapter(models=[])
    mgr._adapters[a.id] = a

    with patch.object(
        AdapterManager,
        "_probe_http_endpoint",
        return_value={"ok": False, "error": "http_401_auth", "http_status": 401},
    ):
        out = await mgr.test_connection(a.id)
    assert out["success"] is False
    assert "401" in str(out.get("message") or out.get("error") or "")
