"""Factory for ExecEnvironmentManager."""

from __future__ import annotations

import os
from typing import Optional

from infra.exec.backends.embedded import EmbeddedExecBackend
from infra.exec.backends.remote_stub import RemoteStubExecBackend
from infra.exec.backends.ssh import SshExecBackend
from infra.exec.manager import ExecEnvironmentManager

_manager: Optional[ExecEnvironmentManager] = None


def create_exec_manager(*, default_backend: str = "") -> ExecEnvironmentManager:
    """Create (or return process singleton) ExecEnvironmentManager.

    Default backend resolution:
      ``AIPLAT_EXEC_BACKEND`` → arg → fixture ``remote_stub`` →
      production/FORBID → ``ssh``|``remote_stub`` → else ``ssh`` if host → ``embedded``.

    Args:
        default_backend: explicit default; empty → env / fixture / embedded.
    """
    global _manager
    if _manager is not None and not default_backend:
        return _manager

    env_backend = (os.getenv("AIPLAT_EXEC_BACKEND") or "").strip()
    fixture = (os.getenv("AIPLAT_EXEC_FIXTURE") or "").strip().lower()
    ssh_ready = bool((os.getenv("AIPLAT_SSH_HOST") or "").strip())
    profile = (os.getenv("AIPLAT_PROFILE") or "").strip().lower()
    forbid = (os.getenv("AIPLAT_FORBID_LEGACY_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    allow_embedded = (os.getenv("AIPLAT_ALLOW_EMBEDDED_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    # 为什么：生产/FORBID 默认远程 hand（ssh|remote_stub），避免静默 embedded/local
    prod_remote = ""
    if profile == "production" or forbid:
        prod_remote = "ssh" if ssh_ready else "remote_stub"
        if (
            env_backend
            and not allow_embedded
            and env_backend.lower() in {"embedded", "local"}
        ):
            env_backend = ""
    chosen = (
        (default_backend or "").strip()
        or env_backend
        or ("remote_stub" if fixture in {"remote_stub", "1", "true", "yes"} else "")
        or prod_remote
        or ("ssh" if ssh_ready else "")
        or "embedded"
    )
    mgr = ExecEnvironmentManager(
        {
            "embedded": EmbeddedExecBackend(),
            "remote_stub": RemoteStubExecBackend(),
            "ssh": SshExecBackend(),
        },
        default_backend=chosen,
    )
    if not default_backend:
        _manager = mgr
    return mgr


def reset_exec_manager_for_tests() -> None:
    """Clear process singleton (unit tests only)."""
    global _manager
    _manager = None
