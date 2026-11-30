"""Compat shim — prefer ``infra.exec.os_sandbox`` (F2-5 / A2-01 move)."""

# exec-bypass-ok: a2-01-harness-shim
from infra.exec.os_sandbox import *  # noqa: F401,F403
