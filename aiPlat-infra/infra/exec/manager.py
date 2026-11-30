"""ExecEnvironmentManager — provision / execute / teardown + lazy session handles."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

from infra.exec.base import ExecBackend
from infra.exec.schemas import ExecCommandResult, ExecHandle, ExecSpec

_log = logging.getLogger("infra.exec.manager")


class ExecEnvironmentManager:
    """Session-scoped lazy provision of Exec handles.

    Args:
        backends: mapping backend_id → ExecBackend.
        default_backend: used when spec.backend empty.
    """

    def __init__(
        self,
        backends: Dict[str, ExecBackend],
        *,
        default_backend: str = "embedded",
    ) -> None:
        """初始化。

        Args:
            backends: available backends.
            default_backend: default backend id.
        """
        self._backends = dict(backends)
        self._default = default_backend
        self._handles: Dict[str, ExecHandle] = {}
        # session_id → handle_id (lazy reuse)
        self._session_handle: Dict[str, str] = {}
        self._provision_ts: Dict[str, float] = {}

    def provision(self, spec: ExecSpec) -> ExecHandle:
        """Provision a new handle (eager).

        Args:
            spec: ExecSpec.
        """
        backend_id = (spec.backend or self._default).strip() or self._default
        be = self._backends.get(backend_id)
        if be is None:
            raise KeyError(f"unknown_exec_backend:{backend_id}")
        t0 = time.perf_counter()
        handle = be.provision(spec)
        self._handles[handle.handle_id] = handle
        if spec.session_id:
            self._session_handle[spec.session_id] = handle.handle_id
        self._provision_ts[handle.handle_id] = time.perf_counter()
        _log.debug(
            "exec provisioned backend=%s handle=%s remote=%s ms=%.2f",
            handle.backend,
            handle.handle_id,
            handle.is_remote,
            (time.perf_counter() - t0) * 1000,
        )
        return handle

    def has_session_handle(self, session_id: str) -> bool:
        """Whether a live handle is bound to the session.

        Args:
            session_id: session correlation id.
        """
        sid = (session_id or "").strip()
        if not sid:
            return False
        hid = self._session_handle.get(sid)
        return bool(hid and hid in self._handles)

    def ensure_handle(
        self,
        session_id: str,
        *,
        backend: str = "",
        labels: Optional[Dict[str, str]] = None,
    ) -> ExecHandle:
        """Lazy provision: reuse session handle or create once.

        Args:
            session_id: session correlation id.
            backend: optional backend override.
            labels: optional labels.
        """
        sid = (session_id or "").strip()
        if sid and sid in self._session_handle:
            hid = self._session_handle[sid]
            h = self._handles.get(hid)
            if h is not None:
                return h
        return self.provision(
            ExecSpec(
                backend=(backend or self._default),
                session_id=sid,
                labels=dict(labels or {}),
            )
        )

    def execute(
        self,
        handle: ExecHandle | str,
        command: str,
        input_data: Dict[str, Any] | None = None,
    ) -> ExecCommandResult:
        """Execute command on handle.

        Args:
            handle: ExecHandle or handle_id.
            command: command name.
            input_data: payload.
        """
        h = handle if isinstance(handle, ExecHandle) else self._handles.get(str(handle))
        if h is None:
            return ExecCommandResult(
                ok=False,
                exit_code=1,
                error="sandbox_dead",
                error_code="EXEC002",
            )
        be = self._backends.get(h.backend)
        if be is None:
            return ExecCommandResult(
                ok=False,
                exit_code=1,
                error="sandbox_dead",
                error_code="EXEC002",
            )
        result = be.execute(h, command, input_data)
        if result.error == "sandbox_dead":
            # Drop dead handle so next ensure re-provisions
            self._handles.pop(h.handle_id, None)
            if h.session_id and self._session_handle.get(h.session_id) == h.handle_id:
                self._session_handle.pop(h.session_id, None)
        return result

    def teardown(self, handle: ExecHandle | str) -> None:
        """Teardown handle.

        Args:
            handle: ExecHandle or handle_id.
        """
        h = handle if isinstance(handle, ExecHandle) else self._handles.get(str(handle))
        if h is None:
            return
        be = self._backends.get(h.backend)
        if be is not None:
            be.teardown(h)
        self._handles.pop(h.handle_id, None)
        self._provision_ts.pop(h.handle_id, None)
        if h.session_id and self._session_handle.get(h.session_id) == h.handle_id:
            self._session_handle.pop(h.session_id, None)

    def kill_hand(self, handle: ExecHandle | str) -> Dict[str, Any]:
        """Force-kill hand for handle; drop so next ensure re-provisions (Q2).

        Args:
            handle: ExecHandle or handle_id.

        Returns:
            Backend diagnostics; empty dict if handle unknown.
        """
        h = handle if isinstance(handle, ExecHandle) else self._handles.get(str(handle))
        if h is None:
            return {"ok": False, "error": "unknown_handle"}
        be = self._backends.get(h.backend)
        info: Dict[str, Any] = {"ok": False}
        if be is not None:
            info = dict(be.kill_hand(h) or {})
        self._handles.pop(h.handle_id, None)
        self._provision_ts.pop(h.handle_id, None)
        if h.session_id and self._session_handle.get(h.session_id) == h.handle_id:
            self._session_handle.pop(h.session_id, None)
        info.setdefault("ok", True)
        info["handle_id"] = h.handle_id
        return info

    def provision_ms(self, handle_id: str) -> Optional[float]:
        """Return wall-clock seconds at provision time (for TTFT fixtures).

        Args:
            handle_id: handle id.
        """
        return self._provision_ts.get(handle_id)

    def health(self) -> Dict[str, Any]:
        """Aggregate backend health.

        Returns:
            Health dict.
        """
        return {
            "ok": True,
            "default_backend": self._default,
            "backends": {k: v.health() for k, v in self._backends.items()},
            "live_handles": len(self._handles),
        }
