"""D-min credential isolation unit tests (internal symbols)."""

from __future__ import annotations

import pytest

from core.harness.infrastructure.credential_isolation import (
    is_credential_host_path,
    reject_sensitive_egress,
    strip_credential_env,
)
from core.harness.infrastructure.gates.sandbox_gate import SandboxGate, Verdict
from core.harness.infrastructure.secrets_manager import SecretsManager
from core.harness.execution.sandbox import StageSandbox


def test_strip_credential_env_expands_beyond_three_prefixes():
    env = {
        "PATH": "/usr/bin",
        "AIPLAT_LLM_API_KEY": "x",
        "OPENAI_API_KEY": "o",
        "ANTHROPIC_API_KEY": "a",
        "DEEPSEEK_API_KEY": "d",
        "DASHSCOPE_API_KEY": "q",
        "MY_CUSTOM_API_KEY": "c",
        "AIPLAT_SANDBOX_CPU_LIMIT": "300",
        "NORMAL": "ok",
    }
    out = strip_credential_env(env)
    assert "PATH" in out and out["NORMAL"] == "ok"
    assert "AIPLAT_SANDBOX_CPU_LIMIT" in out
    for gone in (
        "AIPLAT_LLM_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "DEEPSEEK_API_KEY",
        "DASHSCOPE_API_KEY",
        "MY_CUSTOM_API_KEY",
    ):
        assert gone not in out


def test_stage_sandbox_strips_on_init(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "secret2")
    sb = StageSandbox()
    assert "OPENAI_API_KEY" not in sb._env
    assert "DEEPSEEK_API_KEY" not in sb._env


def test_credential_host_paths():
    assert is_credential_host_path("/tmp/proj/.env")
    assert is_credential_host_path("~/.aws/credentials")
    assert is_credential_host_path("/home/u/secrets.enc")
    assert not is_credential_host_path("/tmp/proj/src/main.py")


def test_sensitive_egress_rejects_openai(monkeypatch):
    monkeypatch.delenv("AIPLAT_SENSITIVE_EGRESS", raising=False)
    reason = reject_sensitive_egress("https://api.openai.com/v1/chat/completions")
    assert reason and "api.openai.com" in reason
    monkeypatch.setenv("AIPLAT_SENSITIVE_EGRESS", "off")
    assert reject_sensitive_egress("https://api.openai.com/v1") is None


@pytest.mark.asyncio
async def test_sandbox_gate_network_sensitive_deny(monkeypatch):
    monkeypatch.delenv("AIPLAT_SENSITIVE_EGRESS", raising=False)
    monkeypatch.delenv("AIPLAT_NETWORK_WHITELIST", raising=False)
    gate = SandboxGate()
    res = await gate.check(
        kind="tool",
        tool_name="http_fetch",
        tool_args={"url": "https://api.anthropic.com/v1/messages"},
    )
    assert res.verdict == Verdict.REJECT
    assert "sensitive" in (res.reason or "").lower() or "anthropic" in (res.reason or "").lower()


def test_secrets_manager_no_env_fallback_by_default(tmp_path, monkeypatch):
    monkeypatch.delenv("AIPLAT_SECRETS_ALLOW_ENV", raising=False)
    monkeypatch.setenv("AIPLAT_SECRETS_KEY_PATH", str(tmp_path / "k"))
    monkeypatch.setenv("AIPLAT_SECRETS_STORE_PATH", str(tmp_path / "s.enc"))
    monkeypatch.setenv("SOME_SECRET_FROM_ENV", "leaked")
    sm = SecretsManager(key_path=tmp_path / "k")
    assert sm.get("SOME_SECRET_FROM_ENV") is None
    monkeypatch.setenv("AIPLAT_SECRETS_ALLOW_ENV", "1")
    assert sm.get("SOME_SECRET_FROM_ENV") == "leaked"


@pytest.mark.asyncio
async def test_adapter_plaintext_forbidden_without_key(tmp_path, monkeypatch):
    from core.services.execution_store import ExecutionStore, ExecutionStoreConfig

    monkeypatch.delenv("AIPLAT_SECRET_KEY", raising=False)
    monkeypatch.delenv("AIPLAT_ALLOW_ADAPTER_PLAINTEXT", raising=False)
    store = ExecutionStore(ExecutionStoreConfig(db_path=str(tmp_path / "e.sqlite3")))
    await store.init()
    with pytest.raises(RuntimeError, match="AIPLAT_SECRET_KEY"):
        await store.upsert_adapter(
            {
                "adapter_id": "x1",
                "name": "X",
                "provider": "OpenAI",
                "api_key": "plain",
                "api_base_url": "https://example.com",
            }
        )


def test_strip_returns_new_mapping():
    d = {"OPENAI_API_KEY": "1", "KEEP": "2"}
    out = strip_credential_env(d)
    assert out["KEEP"] == "2" and "OPENAI_API_KEY" not in out
    assert "OPENAI_API_KEY" in d  # source unchanged
