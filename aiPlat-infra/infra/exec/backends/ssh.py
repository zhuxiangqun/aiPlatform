"""SSH Exec backend — remote hand when AIPLAT_SSH_HOST is set.

Execution occurs on a host outside the core process via ``ssh``; results return
through the infra handle (Phase C remote-hand minimum definition).

Q2-ssh-pkill: ``spawn_hand`` starts a remote OS child; ``kill_hand`` best-effort
``kill -9`` on that pid via ssh, then drops the handle (brain stays local).
"""

from __future__ import annotations

import logging
import os
import shlex
import subprocess
import time
import uuid
from typing import Any, Dict, List, Optional, Set

from infra.exec.base import ExecBackend
from infra.exec.schemas import ExecCommandResult, ExecHandle, ExecSpec

_log = logging.getLogger("infra.exec.ssh")


class SshExecBackend(ExecBackend):
    """SSH-backed remote Exec environment."""

    backend_id = "ssh"

    def __init__(self) -> None:
        """初始化。"""
        self._alive: Set[str] = set()
        self._hand_pids: Dict[str, int] = {}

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

    def _ssh_run(self, remote: str, timeout: float = 30.0) -> subprocess.CompletedProcess:
        """Run a remote shell command via ssh.

        Args:
            remote: remote command string.
            timeout: seconds.

        Returns:
            CompletedProcess (stdout/stderr text).

        Raises:
            RuntimeError: ssh host not configured.
            FileNotFoundError: ssh binary missing.
            subprocess.TimeoutExpired: remote timed out.
        """
        target = self._target()
        if not target:
            raise RuntimeError("ssh_not_configured")
        full = self._ssh_prefix() + [target, remote]
        return subprocess.run(
            full,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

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
            command: command name (ping/echo/run_code/spawn_hand).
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
        if cmd == "spawn_hand":
            return self._spawn_hand(handle, t0)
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

        try:
            proc = self._ssh_run(remote, timeout=float(payload.get("timeout_s") or 30))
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

    def _spawn_hand(self, handle: ExecHandle, t0: float) -> ExecCommandResult:
        """Start a long-lived remote OS child and record its pid.

        Args:
            handle: live handle.
            t0: perf counter start.
        """
        # Why: Q2 needs a remote PID distinct from local brain; sleep is inert fixture work.
        remote = "sh -c 'sleep 3600 >/dev/null 2>&1 & echo $!'"
        try:
            proc = self._ssh_run(remote, timeout=15.0)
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
                metadata={"is_remote": True},
            )
        except RuntimeError as exc:
            return ExecCommandResult(
                ok=False,
                exit_code=1,
                error=str(exc),
                error_code="EXEC001",
                duration_ms=int((time.perf_counter() - t0) * 1000),
                metadata={"is_remote": True},
            )
        if proc.returncode != 0:
            return ExecCommandResult(
                ok=False,
                exit_code=int(proc.returncode or 1),
                error="spawn_hand_failed",
                stderr=(proc.stderr or "")[:4000],
                duration_ms=int((time.perf_counter() - t0) * 1000),
                metadata={"is_remote": True},
            )
        raw = (proc.stdout or "").strip().splitlines()
        try:
            pid = int(raw[-1].strip()) if raw else 0
        except ValueError:
            pid = 0
        if pid <= 0:
            return ExecCommandResult(
                ok=False,
                exit_code=1,
                error="spawn_hand_no_pid",
                stdout=(proc.stdout or "").strip(),
                duration_ms=int((time.perf_counter() - t0) * 1000),
                metadata={"is_remote": True},
            )
        self._hand_pids[handle.handle_id] = pid
        handle.meta["hand_pid"] = pid
        return ExecCommandResult(
            ok=True,
            exit_code=0,
            stdout=str(pid),
            duration_ms=int((time.perf_counter() - t0) * 1000),
            metadata={
                "is_remote": True,
                "hand_pid": pid,
                "brain_pid": os.getpid(),
                "target": self._target() or "",
            },
        )

    def _remote_kill_pid(self, pid: int) -> Dict[str, Any]:
        """Best-effort ``kill -9`` on remote pid.

        Args:
            pid: remote OS pid.

        Returns:
            Attempt diagnostics.
        """
        # Why: host policy may deny kill; still report attempt so brain can re-provision.
        try:
            proc = self._ssh_run(f"kill -9 {int(pid)}", timeout=10.0)
            return {
                "attempted": True,
                "ok": proc.returncode == 0,
                "pid": int(pid),
                "exit_code": int(proc.returncode or 0),
                "stderr": (proc.stderr or "")[:500],
            }
        except Exception as exc:
            _log.debug("remote kill pid=%s failed: %s", pid, exc, exc_info=True)
            return {
                "attempted": True,
                "ok": False,
                "pid": int(pid),
                "error": str(exc)[:200],
            }

    def teardown(self, handle: ExecHandle) -> None:
        """Drop SSH handle and forget tracked remote hand pid.

        Args:
            handle: handle.
        """
        self._hand_pids.pop(handle.handle_id, None)
        self._alive.discard(handle.handle_id)

    def kill_hand(self, handle: ExecHandle) -> Dict[str, Any]:
        """Kill remote hand pid (best-effort) and invalidate handle (Q2).

        Core/brain process stays local. Subsequent execute returns ``sandbox_dead``.

        Args:
            handle: handle.

        Returns:
            Diagnostics including ``remote_kill`` and ``brain_pid``.
        """
        pid = self._hand_pids.pop(handle.handle_id, None)
        if pid is None:
            meta_pid = handle.meta.get("hand_pid")
            try:
                pid = int(meta_pid) if meta_pid is not None else None
            except (TypeError, ValueError):
                pid = None
        remote_kill: Dict[str, Any]
        if pid is not None and int(pid) > 0:
            remote_kill = self._remote_kill_pid(int(pid))
        else:
            remote_kill = {"attempted": False, "ok": False, "reason": "no_hand_pid"}
        self._alive.discard(handle.handle_id)
        handle.meta.pop("hand_pid", None)
        return {
            "ok": True,
            "backend": self.backend_id,
            "is_remote": True,
            "brain_pid": os.getpid(),
            "killed_handle": handle.handle_id,
            "killed_pid": int(pid) if pid else None,
            "remote_kill": remote_kill,
            "target": handle.meta.get("target") or self._target() or "",
        }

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
