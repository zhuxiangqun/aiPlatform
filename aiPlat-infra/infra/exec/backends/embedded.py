"""Embedded (local isomorphic) Exec backend — same API as remote; not a remote hand."""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, Set

from infra.exec.base import ExecBackend
from infra.exec.schemas import ExecCommandResult, ExecHandle, ExecSpec


class EmbeddedExecBackend(ExecBackend):
    """In-process backend for local DX; ``is_remote=False``."""

    backend_id = "embedded"

    def __init__(self) -> None:
        """初始化。"""
        self._alive: Set[str] = set()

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

    def teardown(self, handle: ExecHandle) -> None:
        """Drop handle.

        Args:
            handle: handle.
        """
        self._alive.discard(handle.handle_id)
