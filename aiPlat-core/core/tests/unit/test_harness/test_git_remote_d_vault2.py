"""D-vault-2 Git remote injection unit tests (internal symbols)."""

from __future__ import annotations

import pytest

from infra.secrets import (
    clear_secret_resolver,
    inject_git_remote_url,
    is_token_bearing_url,
    prepare_git_remote,
    redact_git_remote_url,
    register_secret_resolver,
)
from core.harness.infrastructure.credential_isolation import is_credential_host_path
from core.harness.infrastructure.gates.sandbox_gate import SandboxGate, Verdict


@pytest.fixture(autouse=True)
def _clear_resolver():
    clear_secret_resolver()
    yield
    clear_secret_resolver()


def test_redact_strips_userinfo():
    raw = "https://x-access-token:ghp_SECRET123@github.com/org/repo.git"
    assert redact_git_remote_url(raw) == "https://github.com/org/repo.git"
    assert is_token_bearing_url(raw) is True
    assert is_token_bearing_url("https://github.com/org/repo.git") is False


def test_inject_embeds_resolved_token():
    register_secret_resolver(lambda n: {"pat": "tok_abc_xyz"}.get(n))
    op = inject_git_remote_url(
        "https://github.com/org/repo.git",
        token_ref="secret_ref:pat",
    )
    assert "tok_abc_xyz" in op
    assert op.startswith("https://x-access-token:")
    assert redact_git_remote_url(op) == "https://github.com/org/repo.git"


def test_inject_ssh_unchanged():
    register_secret_resolver(lambda n: "tok")
    assert (
        inject_git_remote_url("git@github.com:org/repo.git", token_ref="secret_ref:pat")
        == "git@github.com:org/repo.git"
    )


def test_prepare_git_remote_pair():
    register_secret_resolver(lambda n: {"pat": "secretTOKEN99"}.get(n))
    op, pub = prepare_git_remote(
        "https://github.com/acme/app.git",
        token_ref="secret_ref:pat",
    )
    assert "secretTOKEN99" in op
    assert "secretTOKEN99" not in pub
    assert pub == "https://github.com/acme/app.git"


def test_git_credential_paths_blocked():
    assert is_credential_host_path("~/.git-credentials")
    assert is_credential_host_path("/home/u/.git-credentials")
    assert is_credential_host_path("/tmp/proj/git-credentials")


@pytest.mark.asyncio
async def test_sandbox_rejects_git_credentials_write(monkeypatch):
    monkeypatch.delenv("AIPLAT_SECRET_HANDLE", raising=False)
    monkeypatch.delenv("AIPLAT_SENSITIVE_EGRESS", raising=False)
    monkeypatch.delenv("AIPLAT_NETWORK_WHITELIST", raising=False)
    gate = SandboxGate()
    res = await gate.check(
        kind="tool",
        tool_name="file_write",
        tool_args={},
        file_path="~/.git-credentials",
    )
    assert res.verdict == Verdict.REJECT


def test_configure_team_harness_stores_handle_not_token(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    from core.harness import team_harness as th

    # Reset cached paths if any
    cfg = th.configure_team_harness(
        "https://x-access-token:leak_me_please@github.com/o/r.git",
        branch="main",
        token_secret_ref="github_pat",
    )
    assert "leak_me_please" not in cfg.get("repo_url", "")
    assert cfg["repo_url"] == "https://github.com/o/r.git"
    assert cfg.get("token_secret_ref") == "secret_ref:github_pat"
