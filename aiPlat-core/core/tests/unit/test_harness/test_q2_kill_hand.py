"""Q2: kill hand OS process ≠ kill brain/core; retry via re-provision."""

from __future__ import annotations

import os
import time

import pytest


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def test_kill_hand_core_survives_and_retry(monkeypatch):
    """Spawn real hand child → kill_hand → brain alive → sandbox_dead → re-ping."""
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "embedded")
    monkeypatch.delenv("AIPLAT_EXEC_FIXTURE", raising=False)

    from infra.exec import create_exec_manager, reset_exec_manager_for_tests

    reset_exec_manager_for_tests()
    mgr = create_exec_manager()

    brain_pid = os.getpid()
    handle = mgr.ensure_handle("q2-kill-sess", backend="embedded")
    spawned = mgr.execute(handle, "spawn_hand")
    assert spawned.ok is True
    hand_pid = int(spawned.metadata.get("hand_pid") or spawned.stdout)
    assert hand_pid != brain_pid
    assert _pid_alive(hand_pid)

    info = mgr.kill_hand(handle)
    assert info.get("ok") is True
    assert info.get("brain_pid") == brain_pid
    # allow brief reap window
    for _ in range(20):
        if not _pid_alive(hand_pid):
            break
        time.sleep(0.05)
    assert not _pid_alive(hand_pid), f"hand pid {hand_pid} still alive"
    assert _pid_alive(brain_pid)

    dead = mgr.execute(handle.handle_id, "ping")
    assert dead.error == "sandbox_dead"
    assert dead.error_code == "EXEC002"

    # retry: re-provision new hand
    handle2 = mgr.ensure_handle("q2-kill-sess", backend="embedded")
    ok = mgr.execute(handle2, "ping")
    assert ok.ok is True and ok.stdout == "pong"
    reset_exec_manager_for_tests()


def test_kill_exec_hand_adapter_attributes_hand():
    """Adapter kill_exec_hand attributes hand layer and keeps brain pid."""
    from infra.exec import reset_exec_manager_for_tests

    reset_exec_manager_for_tests()
    from core.harness.execution import exec_adapter as ea

    brain = os.getpid()
    h = ea.ensure_exec_handle("q2-adapter-sess", backend="embedded", reason="q2")
    spawned = ea.execute_via_handle(h, "spawn_hand")
    assert spawned.ok is True
    hand_pid = int(spawned.metadata["hand_pid"])

    info = ea.kill_exec_hand(h)
    assert info.get("ok") is True
    assert info.get("brain_pid") == brain
    assert info.get("layer") == "hand"
    for _ in range(20):
        if not _pid_alive(hand_pid):
            break
        time.sleep(0.05)
    assert not _pid_alive(hand_pid)
    assert _pid_alive(brain)

    reset_exec_manager_for_tests()


def test_remote_stub_kill_hand_and_retry(monkeypatch):
    """Q2 remote path: kill_hand on remote_stub → sandbox_dead → re-provision."""
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "remote_stub")
    monkeypatch.setenv("AIPLAT_EXEC_FIXTURE", "remote_stub")

    from infra.exec import create_exec_manager, reset_exec_manager_for_tests

    reset_exec_manager_for_tests()
    mgr = create_exec_manager()
    brain = os.getpid()
    h = mgr.ensure_handle("q2-remote", backend="remote_stub")
    assert h.is_remote is True
    assert mgr.execute(h, "ping").ok is True

    info = mgr.kill_hand(h)
    assert info.get("ok") is True
    assert info.get("is_remote") is True
    assert info.get("brain_pid") == brain
    assert _pid_alive(brain)

    dead = mgr.execute(h.handle_id, "ping")
    assert dead.error == "sandbox_dead"

    h2 = mgr.ensure_handle("q2-remote", backend="remote_stub")
    assert mgr.execute(h2, "ping").ok is True
    reset_exec_manager_for_tests()


def test_ssh_kill_hand_marks_dead_without_host(monkeypatch):
    """SSH kill_hand drops handle even when host env is mocked."""
    monkeypatch.setenv("AIPLAT_SSH_HOST", "127.0.0.1")
    monkeypatch.delenv("AIPLAT_EXEC_FIXTURE", raising=False)

    from infra.exec import create_exec_manager, reset_exec_manager_for_tests
    from infra.exec.backends.ssh import SshExecBackend
    from infra.exec.schemas import ExecSpec

    reset_exec_manager_for_tests()
    be = SshExecBackend()
    # Avoid real ssh: only provision/kill/execute-dead path
    h = be.provision(ExecSpec(backend="ssh", session_id="q2-ssh"))
    info = be.kill_hand(h)
    assert info.get("ok") is True and info.get("is_remote") is True
    assert info.get("remote_kill", {}).get("attempted") is False
    dead = be.execute(h, "ping")
    assert dead.error == "sandbox_dead"
    reset_exec_manager_for_tests()


def test_ssh_spawn_hand_and_remote_pkill(monkeypatch):
    """Q2-ssh-pkill: spawn_hand records remote pid; kill_hand issues kill -9 via _ssh_run."""
    import subprocess

    monkeypatch.setenv("AIPLAT_SSH_HOST", "fixture.example")
    monkeypatch.delenv("AIPLAT_EXEC_FIXTURE", raising=False)

    from infra.exec import reset_exec_manager_for_tests
    from infra.exec.backends.ssh import SshExecBackend
    from infra.exec.schemas import ExecSpec

    reset_exec_manager_for_tests()
    be = SshExecBackend()
    calls: list[str] = []

    def fake_ssh_run(self, remote: str, timeout: float = 30.0):  # noqa: ARG001
        calls.append(remote)
        if "sleep 3600" in remote or "echo $!" in remote:
            return subprocess.CompletedProcess(args=[], returncode=0, stdout="424242\n", stderr="")
        if remote.strip().startswith("kill -9"):
            return subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
        if remote.strip() == "echo remote_pong":
            return subprocess.CompletedProcess(args=[], returncode=0, stdout="remote_pong\n", stderr="")
        return subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="unexpected")

    monkeypatch.setattr(SshExecBackend, "_ssh_run", fake_ssh_run)

    brain = os.getpid()
    h = be.provision(ExecSpec(backend="ssh", session_id="q2-ssh-pkill"))
    spawned = be.execute(h, "spawn_hand")
    assert spawned.ok is True
    assert int(spawned.metadata["hand_pid"]) == 424242
    assert spawned.metadata["brain_pid"] == brain
    assert any("sleep 3600" in c for c in calls)

    info = be.kill_hand(h)
    assert info.get("ok") is True
    assert info.get("brain_pid") == brain
    assert info.get("killed_pid") == 424242
    assert info.get("remote_kill", {}).get("attempted") is True
    assert info.get("remote_kill", {}).get("ok") is True
    assert any(c.strip().startswith("kill -9 424242") for c in calls)
    assert _pid_alive(brain)

    dead = be.execute(h, "ping")
    assert dead.error == "sandbox_dead"

    h2 = be.provision(ExecSpec(backend="ssh", session_id="q2-ssh-pkill"))
    ok = be.execute(h2, "ping")
    assert ok.ok is True and ok.stdout == "remote_pong"
    reset_exec_manager_for_tests()
