"""Abstract Exec backend — provision / execute / teardown."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict

from infra.exec.schemas import ExecCommandResult, ExecHandle, ExecSpec


class ExecBackend(ABC):
    """Pluggable execution environment backend (infra substrate)."""

    backend_id: str = "base"

    @abstractmethod
    def provision(self, spec: ExecSpec) -> ExecHandle:
        """Create an environment handle.

        Args:
            spec: desired environment.

        Returns:
            ExecHandle ready for execute.
        """

    @abstractmethod
    def execute(
        self,
        handle: ExecHandle,
        command: str,
        input_data: Dict[str, Any] | None = None,
    ) -> ExecCommandResult:
        """Run a named command against the handle.

        Args:
            handle: from provision.
            command: opaque command name (e.g. ``run_code``, ``shell``, ``ping``).
            input_data: command payload.

        Returns:
            ExecCommandResult (may set error=sandbox_dead).
        """

    @abstractmethod
    def teardown(self, handle: ExecHandle) -> None:
        """Release resources for the handle.

        Args:
            handle: handle to destroy.
        """

    def kill_hand(self, handle: ExecHandle) -> Dict[str, Any]:
        """Force-kill the hand process/resources for a handle (Q2).

        Default: teardown. Backends with OS children should SIGKILL them.

        Args:
            handle: live handle.

        Returns:
            Diagnostics (e.g. ``killed_pid``, ``ok``).
        """
        self.teardown(handle)
        return {"ok": True, "backend": self.backend_id}

    def health(self) -> Dict[str, Any]:
        """Backend health snapshot.

        Returns:
            Dict with at least ``backend_id`` and ``ok``.
        """
        return {"backend_id": self.backend_id, "ok": True}
