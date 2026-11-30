"""Remote-stub Exec backend — CI/Q6 fixture for remote hand without real hosts.

Satisfies Phase C remote-hand minimum: result path does not rely on a local
sandbox subprocess; attributed as ``is_remote=True`` via infra handle.
Production remote target when SSH is configured: use ``ssh`` backend instead.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, Set

from infra.exec.base import ExecBackend
from infra.exec.schemas import ExecCommandResult, ExecHandle, ExecSpec


class RemoteStubExecBackend(ExecBackend):
    """Simulated remote hand for automated fixtures."""

    backend_id = "remote_stub"

    def __init__(self) -> None:
        """初始化。"""
        self._alive: Set[str] = set()

    def provision(self, spec: ExecSpec) -> ExecHandle:
        """Provision remote-stub handle.

        Args:
            spec: ExecSpec.
        """
        hid = f"rstub-{uuid.uuid4().hex[:12]}"
        self._alive.add(hid)
        return ExecHandle(
            handle_id=hid,
            backend=self.backend_id,
            session_id=spec.session_id,
            is_remote=True,
            meta={"fixture": "remote_stub", "labels": dict(spec.labels)},
        )

    def execute(
        self,
        handle: ExecHandle,
        command: str,
        input_data: Dict[str, Any] | None = None,
    ) -> ExecCommandResult:
        """Execute on stub remote (no local docker/bwrap/seatbelt).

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
                metadata={"is_remote": True},
            )
        payload = input_data or {}
        cmd = (command or "").strip()
        if cmd == "ping":
            out = "remote_pong"
        elif cmd == "echo":
            out = f"remote:{payload.get('text', '')}"
        elif cmd == "run_code":
            out = f"remote_ack:{payload.get('language', 'unknown')}"
        elif cmd == "die":
            # Fault injection: kill handle then report sandbox_dead
            self._alive.discard(handle.handle_id)
            return ExecCommandResult(
                ok=False,
                exit_code=1,
                error="sandbox_dead",
                error_code="EXEC002",
                duration_ms=int((time.perf_counter() - t0) * 1000),
                metadata={"is_remote": True, "injected": True},
            )
        else:
            return ExecCommandResult(
                ok=False,
                exit_code=2,
                error=f"unknown_command:{cmd}",
                duration_ms=int((time.perf_counter() - t0) * 1000),
                metadata={"is_remote": True},
            )
        return ExecCommandResult(
            ok=True,
            exit_code=0,
            stdout=out,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            metadata={"is_remote": True, "backend": self.backend_id},
        )

    def teardown(self, handle: ExecHandle) -> None:
        """Teardown stub handle.

        Args:
            handle: handle.
        """
        self._alive.discard(handle.handle_id)

    def kill_hand(self, handle: ExecHandle) -> Dict[str, Any]:
        """Force-drop remote-stub hand (Q2 remote fixture).

        Args:
            handle: handle.

        Returns:
            Diagnostics; brain stays in-process.
        """
        import os

        self._alive.discard(handle.handle_id)
        return {
            "ok": True,
            "backend": self.backend_id,
            "is_remote": True,
            "brain_pid": os.getpid(),
            "killed_handle": handle.handle_id,
        }
