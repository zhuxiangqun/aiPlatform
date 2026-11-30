"""Phase C1: infra Exec Environment provision / execute / teardown."""

from __future__ import annotations

import pytest

from infra.exec import (
    ExecSpec,
    create_exec_manager,
    reset_exec_manager_for_tests,
)


@pytest.fixture(autouse=True)
def _reset():
    reset_exec_manager_for_tests()
    yield
    reset_exec_manager_for_tests()


def test_embedded_provision_execute_teardown():
    mgr = create_exec_manager(default_backend="embedded")
    h = mgr.provision(ExecSpec(backend="embedded", session_id="s1"))
    assert h.is_remote is False
    r = mgr.execute(h, "ping")
    assert r.ok and r.stdout == "pong"
    mgr.teardown(h)
    dead = mgr.execute(h, "ping")
    assert dead.error == "sandbox_dead"


def test_remote_stub_is_remote_and_sandbox_dead_injection():
    mgr = create_exec_manager(default_backend="remote_stub")
    h = mgr.provision(ExecSpec(backend="remote_stub", session_id="s2"))
    assert h.is_remote is True
    assert mgr.execute(h, "echo", {"text": "x"}).stdout == "remote:x"
    dead = mgr.execute(h, "die")
    assert dead.error == "sandbox_dead"
    # handle dropped — re-ensure gets new handle
    h2 = mgr.ensure_handle("s2", backend="remote_stub")
    assert h2.handle_id != h.handle_id
    assert mgr.execute(h2, "ping").ok


def test_lazy_ensure_reuses_session_handle():
    mgr = create_exec_manager(default_backend="remote_stub")
    assert mgr.has_session_handle("sess") is False
    h1 = mgr.ensure_handle("sess")
    h2 = mgr.ensure_handle("sess")
    assert h1.handle_id == h2.handle_id
    assert mgr.has_session_handle("sess") is True


def test_ssh_backend_requires_host(monkeypatch):
    monkeypatch.delenv("AIPLAT_SSH_HOST", raising=False)
    mgr = create_exec_manager(default_backend="ssh")
    with pytest.raises(RuntimeError, match="ssh_not_configured"):
        mgr.provision(ExecSpec(backend="ssh", session_id="s_ssh"))


def test_ssh_backend_provision_when_host_set(monkeypatch):
    monkeypatch.setenv("AIPLAT_SSH_HOST", "example.invalid")
    reset_exec_manager_for_tests()
    mgr = create_exec_manager(default_backend="ssh")
    h = mgr.provision(ExecSpec(backend="ssh", session_id="s_ssh2"))
    assert h.is_remote is True
    assert h.backend == "ssh"
    # No real SSH: execute may fail with ssh binary / connect — still not sandbox_dead
    r = mgr.execute(h, "ping")
    assert r.error != "sandbox_dead" or r.ok
    mgr.teardown(h)
