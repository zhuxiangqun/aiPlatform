"""D-vault-3 egress proxy unit tests (internal symbols)."""

from __future__ import annotations

import pytest

from infra.secrets import (
    clear_secret_resolver,
    classify_egress,
    plan_proxied_egress,
    register_secret_resolver,
)
from core.harness.infrastructure.secret_handle_bridge import plan_tool_egress
from core.harness.infrastructure.gates.sandbox_gate import SandboxGate, Verdict


@pytest.fixture(autouse=True)
def _clear_resolver(monkeypatch):
    clear_secret_resolver()
    monkeypatch.delenv("AIPLAT_EGRESS_PROXY_URL", raising=False)
    monkeypatch.delenv("AIPLAT_EGRESS_PROXY", raising=False)
    yield
    clear_secret_resolver()


def test_classify_denies_direct_sensitive():
    d = classify_egress("https://api.openai.com/v1/chat", via_proxy=False)
    assert d.allowed is False
    assert d.mode == "deny"


def test_classify_proxy_requires_url(monkeypatch):
    d = classify_egress("https://api.openai.com/v1", via_proxy=True)
    assert d.allowed is False
    monkeypatch.setenv("AIPLAT_EGRESS_PROXY_URL", "http://127.0.0.1:18080")
    d2 = classify_egress("https://api.openai.com/v1", via_proxy=True)
    assert d2.allowed is True
    assert d2.mode == "proxy"
    assert "18080" in d2.proxy_url


def test_plan_builds_auth_from_secret_ref(monkeypatch):
    monkeypatch.setenv("AIPLAT_EGRESS_PROXY_URL", "http://proxy.local:8080")
    register_secret_resolver(lambda n: {"mcp_tok": "tok_LIVE_99"}.get(n))
    plan = plan_proxied_egress(
        "https://api.anthropic.com/v1/messages",
        via_proxy=True,
        token_ref="secret_ref:mcp_tok",
    )
    assert plan["allowed"] is True
    assert plan["headers"]["Authorization"] == "Bearer tok_LIVE_99"
    assert "tok_LIVE_99" not in plan["dest"]


def test_plan_tool_egress_bridge(monkeypatch):
    monkeypatch.setenv("AIPLAT_EGRESS_PROXY_URL", "http://proxy.local:9")
    register_secret_resolver(lambda n: {"t": "abc"}.get(n))
    plan = plan_tool_egress(
        "https://api.github.com/repos/o/r",
        via_proxy=True,
        token_ref="secret_ref:t",
    )
    assert plan["mode"] == "proxy"
    assert plan["headers"]["Authorization"] == "Bearer abc"


@pytest.mark.asyncio
async def test_sandbox_direct_sensitive_still_rejected(monkeypatch):
    monkeypatch.delenv("AIPLAT_SECRET_HANDLE", raising=False)
    monkeypatch.delenv("AIPLAT_SENSITIVE_EGRESS", raising=False)
    monkeypatch.delenv("AIPLAT_NETWORK_WHITELIST", raising=False)
    gate = SandboxGate()
    res = await gate.check(
        kind="tool",
        tool_name="http_fetch",
        tool_args={"url": "https://api.openai.com/v1/models"},
    )
    assert res.verdict == Verdict.REJECT


@pytest.mark.asyncio
async def test_sandbox_via_proxy_allowed(monkeypatch):
    monkeypatch.setenv("AIPLAT_EGRESS_PROXY_URL", "http://127.0.0.1:9999")
    monkeypatch.delenv("AIPLAT_SECRET_HANDLE", raising=False)
    monkeypatch.delenv("AIPLAT_SENSITIVE_EGRESS", raising=False)
    monkeypatch.delenv("AIPLAT_NETWORK_WHITELIST", raising=False)
    gate = SandboxGate()
    res = await gate.check(
        kind="tool",
        tool_name="http_fetch",
        tool_args={
            "url": "https://api.openai.com/v1/models",
            "via_proxy": True,
        },
    )
    assert res.verdict == Verdict.PASS


@pytest.mark.asyncio
async def test_sandbox_via_proxy_without_url_rejected(monkeypatch):
    monkeypatch.delenv("AIPLAT_EGRESS_PROXY_URL", raising=False)
    monkeypatch.delenv("AIPLAT_SECRET_HANDLE", raising=False)
    monkeypatch.delenv("AIPLAT_NETWORK_WHITELIST", raising=False)
    gate = SandboxGate()
    res = await gate.check(
        kind="tool",
        tool_name="http_fetch",
        tool_args={
            "url": "https://api.anthropic.com/v1/messages",
            "via_proxy": True,
        },
    )
    assert res.verdict == Verdict.REJECT
