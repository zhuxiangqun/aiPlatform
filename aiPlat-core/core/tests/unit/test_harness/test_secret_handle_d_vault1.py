"""D-vault-1 Secret Handle unit tests (internal symbols)."""

from __future__ import annotations

import pytest

from infra.secrets import (
    SecretRef,
    clear_secret_resolver,
    parse_secret_ref,
    register_secret_resolver,
    resolve_secret_ref,
)
from core.harness.infrastructure.secret_handle_bridge import (
    find_plaintext_secret_args,
    resolve_tool_secret_args,
    secret_handle_enforced,
    wire_secret_resolver,
)
from core.harness.infrastructure.gates.sandbox_gate import SandboxGate, Verdict


@pytest.fixture(autouse=True)
def _clear_resolver():
    clear_secret_resolver()
    yield
    clear_secret_resolver()


def test_parse_secret_ref_forms():
    assert parse_secret_ref({"secret_ref": "llm_key"}).name == "llm_key"
    assert parse_secret_ref("secret_ref:llm_key").name == "llm_key"
    assert parse_secret_ref(SecretRef(name="x")).name == "x"
    assert parse_secret_ref("plain-token-value") is None
    assert parse_secret_ref({"api_key": "x"}) is None


def test_resolve_requires_resolver():
    with pytest.raises(RuntimeError, match="resolver not registered"):
        resolve_secret_ref("secret_ref:missing")


def test_resolve_via_registered_fn():
    store = {"llm_key": "sk-test-plaintext"}
    register_secret_resolver(lambda n: store.get(n))
    assert resolve_secret_ref("secret_ref:llm_key") == "sk-test-plaintext"
    assert resolve_secret_ref({"secret_ref": "nope"}) is None


def test_find_plaintext_secret_args():
    bad = find_plaintext_secret_args(
        {"api_key": "sk-live-abcdefgh", "url": "https://example.com"}
    )
    assert "api_key" in bad
    ok = find_plaintext_secret_args(
        {"api_key": "secret_ref:llm_key", "url": "https://example.com"}
    )
    assert ok == []
    ok2 = find_plaintext_secret_args({"api_key": {"secret_ref": "llm_key"}})
    assert ok2 == []


def test_resolve_tool_secret_args():
    register_secret_resolver(lambda n: {"k1": "plain-1"}.get(n))
    args, keys = resolve_tool_secret_args(
        {"api_key": "secret_ref:k1", "model": "m"}
    )
    assert args["api_key"] == "plain-1"
    assert "api_key" in keys
    assert args["model"] == "m"


def test_secret_handle_enforced_escape(monkeypatch):
    monkeypatch.delenv("AIPLAT_SECRET_HANDLE", raising=False)
    assert secret_handle_enforced() is True
    monkeypatch.setenv("AIPLAT_SECRET_HANDLE", "off")
    assert secret_handle_enforced() is False


def test_wire_secret_resolver_binds_manager(monkeypatch):
    class _FakeSM:
        def get(self, name: str):
            return {"unit_key": "unit-plain"}.get(name)

    monkeypatch.setattr(
        "core.harness.infrastructure.secrets_manager.get_secrets_manager",
        lambda: _FakeSM(),
    )
    assert wire_secret_resolver() is True
    assert resolve_secret_ref("secret_ref:unit_key") == "unit-plain"


@pytest.mark.asyncio
async def test_sandbox_gate_rejects_plaintext_api_key(monkeypatch):
    monkeypatch.delenv("AIPLAT_SECRET_HANDLE", raising=False)
    monkeypatch.delenv("AIPLAT_SENSITIVE_EGRESS", raising=False)
    monkeypatch.delenv("AIPLAT_NETWORK_WHITELIST", raising=False)
    gate = SandboxGate()
    res = await gate.check(
        kind="tool",
        tool_name="http_fetch",
        tool_args={"api_key": "sk-live-abcdefghijklmnop", "url": "https://example.com"},
    )
    assert res.verdict == Verdict.REJECT
    assert "secret" in (res.reason or "").lower() or "plaintext" in (res.reason or "").lower()


@pytest.mark.asyncio
async def test_sandbox_gate_allows_secret_ref(monkeypatch):
    monkeypatch.delenv("AIPLAT_SECRET_HANDLE", raising=False)
    monkeypatch.delenv("AIPLAT_SENSITIVE_EGRESS", raising=False)
    monkeypatch.delenv("AIPLAT_NETWORK_WHITELIST", raising=False)
    gate = SandboxGate()
    res = await gate.check(
        kind="tool",
        tool_name="http_fetch",
        tool_args={"api_key": "secret_ref:llm_key", "url": "https://example.com/path"},
    )
    assert res.verdict == Verdict.PASS


@pytest.mark.asyncio
async def test_sandbox_gate_secret_handle_off(monkeypatch):
    monkeypatch.setenv("AIPLAT_SECRET_HANDLE", "off")
    monkeypatch.delenv("AIPLAT_SENSITIVE_EGRESS", raising=False)
    monkeypatch.delenv("AIPLAT_NETWORK_WHITELIST", raising=False)
    gate = SandboxGate()
    res = await gate.check(
        kind="tool",
        tool_name="http_fetch",
        tool_args={"api_key": "sk-live-abcdefghijklmnop", "url": "https://example.com"},
    )
    assert res.verdict == Verdict.PASS
