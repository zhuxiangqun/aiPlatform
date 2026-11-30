"""SSH Exec backend — remote hand when AIPLAT_SSH_HOST is set.

Execution occurs on a host outside the core process via ``ssh``; results return
through the infra handle (Phase C remote-hand minimum definition).
"""

from __future__ import annotations

import os
import shlex
import subprocess
import time
import uuid
from typing import Any, Dict, List, Optional, Set

from infra.exec.base import ExecBackend
from infra.exec.schemas import ExecCommandResult, ExecHandle, ExecSpec


class SshExecBackend(ExecBackend):
    """SSH-backed remote Exec environment."""

    backend_id = "ssh"

    def __init__(self) -> None:
        """初始化。"""
        self._alive: Set[str] = set()

    def _target(self) -> Optional[str]:
        host = (os.getenv("AIPLAT_SSH_HOST") or "").strip()
        if not host:
            return None
        user = (os.getenv("AIPLAT_SSH_USER") or "").strip()
        return f"{user}@{host}" if user else host

    def _ssh_prefix(self) -> List[str]:
        port = (os.getenv("AIPLAT_SSH_PORT") or "22").strip()
        ident = (os.getenv("AIPLAT_SSH_IDENTITY_FILE") or "").strip()
        args = [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=accept-new",
            "-o",
            "ConnectTimeout=5",
        ]
        if port:
            args += ["-p", str(port)]
        if ident:
            args += ["-i", ident]
        return args

    def provision(self, spec: ExecSpec) -> ExecHandle:
        """Provision SSH handle (validates host env).

        Args:
            spec: ExecSpec.
        """
        if self._target() is None:
            raise RuntimeError("ssh_not_configured")
        hid = f"ssh-{uuid.uuid4().hex[:12]}"
        self._alive.add(hid)
        return ExecHandle(
            handle_id=hid,
            backend=self.backend_id,
            session_id=spec.session_id,
            is_remote=True,
            meta={"target": self._target()},
        )

    def execute(
        self,
        handle: ExecHandle,
        command: str,
        input_data: Dict[str, Any] | None = None,
    ) -> ExecCommandResult:
        """Run command on remote host via ssh.

        Args:
            handle: handle.
            command: command name (ping/echo/run_code).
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
        target = self._target()
        if not target:
            return ExecCommandResult(
                ok=False,
                exit_code=1,
                error="ssh_not_configured",
                error_code="EXEC001",
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        payload = input_data or {}
        cmd = (command or "").strip()
        if cmd == "ping":
            remote = "echo remote_pong"
        elif cmd == "echo":
            text = str(payload.get("text", "")).replace("'", "")
            remote = f"echo {shlex.quote('remote:' + text)}"
        elif cmd == "run_code":
            # Conservative: only echo ack unless AIPLAT_SSH_ALLOW_CODE=1
            if (os.getenv("AIPLAT_SSH_ALLOW_CODE") or "").strip().lower() not in {
                "1",
                "true",
                "yes",
            }:
                return ExecCommandResult(
                    ok=True,
                    exit_code=0,
                    stdout=f"remote_ack:{payload.get('language', 'unknown')}",
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                    metadata={"is_remote": True, "code_gated": True},
                )
            lang = str(payload.get("language") or "python").lower()
            if lang not in {"python", "py"}:
                return ExecCommandResult(
                    ok=False,
                    exit_code=2,
                    error="ssh_only_supports_python",
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                )
            # Intentionally not exec'ing arbitrary code in default path.
            remote = "echo remote_ack_python"
        else:
            return ExecCommandResult(
                ok=False,
                exit_code=2,
                error=f"unknown_command:{cmd}",
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )

        full = self._ssh_prefix() + [target, remote]
        try:
            proc = subprocess.run(
                full,
                capture_output=True,
                text=True,
                timeout=float(payload.get("timeout_s") or 30),
                check=False,
            )
        except subprocess.TimeoutExpired:
            return ExecCommandResult(
                ok=False,
                exit_code=124,
                error="timeout",
                error_code="EXEC003",
                duration_ms=int((time.perf_counter() - t0) * 1000),
                metadata={"is_remote": True},
            )
        except FileNotFoundError:
            return ExecCommandResult(
                ok=False,
                exit_code=127,
                error="ssh_binary_missing",
                error_code="EXEC001",
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        ok = proc.returncode == 0
        return ExecCommandResult(
            ok=ok,
            exit_code=int(proc.returncode or 0),
            stdout=(proc.stdout or "").strip(),
            stderr=(proc.stderr or "")[:4000],
            error=None if ok else "non_zero_exit",
            duration_ms=int((time.perf_counter() - t0) * 1000),
            metadata={"is_remote": True, "target": target},
        )

    def teardown(self, handle: ExecHandle) -> None:
        """Drop SSH handle.

        Args:
            handle: handle.
        """
        self._alive.discard(handle.handle_id)

    def health(self) -> Dict[str, Any]:
        """SSH backend health.

        Returns:
            Health dict.
        """
        target = self._target()
        return {
            "backend_id": self.backend_id,
            "ok": bool(target),
            "configured": bool(target),
            "target": target or "",
        }
