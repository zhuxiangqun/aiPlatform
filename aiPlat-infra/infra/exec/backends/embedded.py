"""Embedded (local isomorphic) Exec backend — same API as remote; not a remote hand."""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import time
import uuid
from typing import Any, Dict, Optional, Set

from infra.exec.base import ExecBackend
from infra.exec.schemas import ExecCommandResult, ExecHandle, ExecSpec

_log = logging.getLogger("infra.exec.embedded")


class EmbeddedExecBackend(ExecBackend):
    """In-process backend for local DX; ``is_remote=False``.

    Q2: ``spawn_hand`` can start a real OS child; ``kill_hand`` SIGKILLs it
    without affecting the core/brain process.
    """

    backend_id = "embedded"

    def __init__(self) -> None:
        """初始化。"""
        self._alive: Set[str] = set()
        self._hand_procs: Dict[str, subprocess.Popen] = {}

    def provision(self, spec: ExecSpec) -> ExecHandle:
        """Create local handle.

        Args:
            spec: ExecSpec.
        """
        hid = f"emb-{uuid.uuid4().hex[:12]}"
        self._alive.add(hid)
        return ExecHandle(
            handle_id=hid,
            backend=self.backend_id,
            session_id=spec.session_id,
            is_remote=False,
            meta={"workdir": spec.workdir, "network": spec.network},
        )

    def execute(
        self,
        handle: ExecHandle,
        command: str,
        input_data: Dict[str, Any] | None = None,
    ) -> ExecCommandResult:
        """Execute against embedded handle (no agent semantics).

        Args:
            handle: handle.
            command: command name.
            input_data: payload.
        """
        t0 = time.perf_counter()
        if handle.handle_id not in self._alive:
            return ExecCommandResult(
                ok=False,
                exit_code=1,
                error="sandbox_dead",
                error_code="EXEC002",
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        payload = input_data or {}
        cmd = (command or "").strip()
        if cmd == "ping":
            out = "pong"
        elif cmd == "echo":
            out = str(payload.get("text", ""))
        elif cmd == "run_code":
            # Embedded does not eval arbitrary code — return ack only (safe stub).
            out = f"embedded_ack:{payload.get('language', 'unknown')}"
        elif cmd == "spawn_hand":
            return self._spawn_hand(handle, t0)
        elif cmd == "die":
            info = self.kill_hand(handle)
            return ExecCommandResult(
                ok=False,
                exit_code=1,
                error="sandbox_dead",
                error_code="EXEC002",
                duration_ms=int((time.perf_counter() - t0) * 1000),
                metadata={"injected": True, **info},
            )
        else:
            return ExecCommandResult(
                ok=False,
                exit_code=2,
                error=f"unknown_command:{cmd}",
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        return ExecCommandResult(
            ok=True,
            exit_code=0,
            stdout=out,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            metadata={"is_remote": False},
        )

    def _spawn_hand(self, handle: ExecHandle, t0: float) -> ExecCommandResult:
        """Start a long-lived OS child representing the hand process.

        Args:
            handle: live handle.
            t0: perf counter start.
        """
        self._reap_hand(handle.handle_id)
        # Why: Q2 fixture needs a real PID distinct from the brain/core process.
        proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(3600)"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._hand_procs[handle.handle_id] = proc
        handle.meta["hand_pid"] = int(proc.pid)
        return ExecCommandResult(
            ok=True,
            exit_code=0,
            stdout=str(proc.pid),
            duration_ms=int((time.perf_counter() - t0) * 1000),
            metadata={"is_remote": False, "hand_pid": int(proc.pid), "brain_pid": os.getpid()},
        )

    def _reap_hand(self, handle_id: str) -> Optional[int]:
        """Kill and drop any prior hand child for handle_id.

        Args:
            handle_id: handle id.

        Returns:
            Killed pid if any.
        """
        proc = self._hand_procs.pop(handle_id, None)
        if proc is None:
            return None
        pid = int(proc.pid)
        try:
            if proc.poll() is None:
                proc.kill()
                try:
                    proc.wait(timeout=2)
                except Exception:
                    _log.debug("wait hand pid=%s timed out", pid, exc_info=True)
        except Exception:
            _log.debug("kill hand pid=%s failed", pid, exc_info=True)
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass  # noqa: cleanup-best-effort
        return pid

    def kill_hand(self, handle: ExecHandle) -> Dict[str, Any]:
        """SIGKILL OS hand child and mark handle dead (Q2).

        Args:
            handle: handle.

        Returns:
            Diagnostics including ``killed_pid`` and ``brain_pid``.
        """
        brain = os.getpid()
        killed = self._reap_hand(handle.handle_id)
        self._alive.discard(handle.handle_id)
        return {
            "ok": True,
            "backend": self.backend_id,
            "killed_pid": killed,
            "brain_pid": brain,
            "hand_was_alive": killed is not None,
        }

    def teardown(self, handle: ExecHandle) -> None:
        """Drop handle and any OS hand child.

        Args:
            handle: handle.
        """
        self._reap_hand(handle.handle_id)
        self._alive.discard(handle.handle_id)
