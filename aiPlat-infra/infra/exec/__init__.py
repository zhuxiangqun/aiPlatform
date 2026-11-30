"""infra.exec — Exec Environment capability surface (Phase C).

API: provision(spec) → handle; execute(handle, command, input) → result; teardown(handle).
"""

from infra.exec.factory import create_exec_manager, reset_exec_manager_for_tests
from infra.exec.manager import ExecEnvironmentManager
from infra.exec.schemas import ExecCommandResult, ExecHandle, ExecSpec

__all__ = [
    "ExecCommandResult",
    "ExecEnvironmentManager",
    "ExecHandle",
    "ExecSpec",
    "create_exec_manager",
    "reset_exec_manager_for_tests",
]
