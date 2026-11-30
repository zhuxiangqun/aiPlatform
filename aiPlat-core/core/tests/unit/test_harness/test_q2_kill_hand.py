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
