"""Exec Environment schemas — provision / execute / teardown handle surface."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class ExecSpec:
    """Desired execution environment (no agent/business semantics).

    Args:
        backend: backend id (``embedded`` / ``remote_stub`` / ``ssh``).
        session_id: opaque session correlation id from caller.
        labels: optional free-form labels (not interpreted as agent roles).
        workdir: optional working directory hint for backends that need it.
        network: whether outbound network is requested.
    """

    backend: str = "embedded"
    session_id: str = ""
    labels: Dict[str, str] = field(default_factory=dict)
    workdir: str = ""
    network: bool = False


@dataclass
class ExecHandle:
    """Opaque handle returned by ``provision``.

    Args:
        handle_id: unique id within the manager process.
        backend: backend that owns this handle.
        session_id: correlation id.
        is_remote: True if execution is outside the core host (remote hand).
        meta: backend-private metadata (must not hold secrets in cleartext long-term).
    """

    handle_id: str
    backend: str
    session_id: str = ""
    is_remote: bool = False
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExecCommandResult:
    """Result of ``execute(handle, command, input)``.

    Args:
        ok: whether the command succeeded.
        exit_code: process-like exit code.
        stdout: captured stdout (may be truncated by backend).
        stderr: captured stderr.
        error: structured error token (e.g. ``sandbox_dead``) or message.
        error_code: optional InfraErrorCode string.
        duration_ms: wall time for the execute call.
        metadata: extra non-secret diagnostics.
    """

    ok: bool
    exit_code: int = 0
    stdout: str = ""
    stderr: str = ""
    error: Optional[str] = None
    error_code: Optional[str] = None
    duration_ms: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
