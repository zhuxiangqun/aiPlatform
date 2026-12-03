"""Q2 ci-host-min：CI runner（ubuntu-latest 等）当真主机验真杀 hand。

非目标：不替代专用自托管物理机；不宣称 Q2 达标。
金路径：AIPLAT_Q2_CI_HOST=1 → spawn → kill → brain 活 / hand 死 → 归因 hand → 回执。
"""

from __future__ import annotations

import json
import os
import socket
import time
from pathlib import Path

import pytest


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _wait_dead(pid: int, *, timeout_s: float = 2.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if not _pid_alive(pid):
            return True
        time.sleep(0.05)
    return not _pid_alive(pid)


@pytest.mark.ci_host
def test_q2_ci_host_min_kill_hand_and_receipt(monkeypatch, tmp_path):
    """CI runner 真杀：hand≠brain；归因 hand；证据写入 AIPLAT_HOME。"""
    if (os.environ.get("AIPLAT_Q2_CI_HOST") or "").strip() not in {"1", "true", "yes", "y"}:
        pytest.skip("set AIPLAT_Q2_CI_HOST=1 to run CI-host kill path")

    host_id = (os.environ.get("AIPLAT_HOST_ID") or "").strip() or f"ci-{socket.gethostname()}"
    monkeypatch.setenv("AIPLAT_HOST_ID", host_id)
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "embedded")
    monkeypatch.setenv("AIPLAT_Q2_CI_HOST", "1")
    monkeypatch.delenv("AIPLAT_EXEC_FIXTURE", raising=False)

    from infra.exec import reset_exec_manager_for_tests
    from core.harness.execution import exec_adapter as ea
    from core.harness.execution.pipeline_run_store import get_pipeline_run_store
    from core.harness.observability.failure_attribution import (
        aggregate_failure_domains,
    )

    reset_exec_manager_for_tests()
    ea._clear_session_markers()
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None

    brain_pid = os.getpid()
    session_id = "q2-ci-host"
    run_id = "run-q2-ci-host"
    store = get_pipeline_run_store()
    store.create_run(run_id, session_id, total_stages=1)

    handle = ea.ensure_exec_handle(session_id, backend="embedded", reason="ci_host")
    spawned = ea.execute_via_handle(handle, "spawn_hand")
    assert spawned.ok is True
    hand_pid = int(spawned.metadata.get("hand_pid") or spawned.stdout)
    assert hand_pid != brain_pid
    assert _pid_alive(hand_pid)

    info = ea.kill_exec_hand(handle)
    assert info.get("ok") is True
    assert info.get("brain_pid") == brain_pid
    assert info.get("layer") == "hand"
    assert _wait_dead(hand_pid)
    assert _pid_alive(brain_pid)

    dead = ea.execute_via_handle(handle, "ping")
    dead_flag, reason = ea.map_sandbox_dead(dead)
    assert dead_flag is True
    assert reason == "sandbox_dead"

    agg = aggregate_failure_domains(session_id, limit=50)
    assert int(agg.get("total") or 0) >= 1
    by_layer = agg.get("by_layer") or {}
    assert int(by_layer.get("hand") or 0) >= 1

    receipt_dir = Path(tmp_path) / "q2_ci_host"
    receipt_dir.mkdir(parents=True, exist_ok=True)
    receipt = {
        "kind": "q2_ci_host_min",
        "host_id": host_id,
        "hostname": socket.gethostname(),
        "session_id": session_id,
        "brain_pid": brain_pid,
        "hand_pid": hand_pid,
        "hand_alive_after_kill": _pid_alive(hand_pid),
        "brain_alive_after_kill": _pid_alive(brain_pid),
        "attribution_hand": int(by_layer.get("hand") or 0),
    }
    (receipt_dir / "receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    assert receipt["hand_alive_after_kill"] is False
    assert receipt["brain_alive_after_kill"] is True
