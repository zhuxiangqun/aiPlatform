"""Exec Adapter — Harness 侧调用 infra Exec 面（Phase C；内部符号）。

非目标：不替代现有 StageSandbox 全量；先提供同构 API + lazy provision。
读序：ensure_exec_handle → infra.create_exec_manager().ensure_handle；
execute_via_handle → manager.execute；sandbox_dead 映射 FailoverReason。
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, Optional, Tuple

_log = logging.getLogger("aiplat.exec_adapter")

# session_id → first-token / first-provision markers（Q6 TTFT 夹具）
_session_markers: Dict[str, Dict[str, float]] = {}


def _manager():
    from infra.exec import create_exec_manager

    return create_exec_manager()


def default_exec_backend() -> str:
    """Resolve default backend for this process.

    Returns:
        Backend id string.
    """
    env = (os.getenv("AIPLAT_EXEC_BACKEND") or "").strip()
    if env:
        return env
    fixture = (os.getenv("AIPLAT_EXEC_FIXTURE") or "").strip().lower()
    if fixture in {"remote_stub", "1", "true", "yes"}:
        return "remote_stub"
    return "embedded"


def mark_session_first_token(session_id: str) -> None:
    """Record first-token wall time for TTFT fixtures (optional call site).

    Args:
        session_id: session id.
    """
    sid = (session_id or "").strip()
    if not sid:
        return
    bucket = _session_markers.setdefault(sid, {})
    bucket.setdefault("first_token_at", time.perf_counter())


def ensure_exec_handle(
    session_id: str,
    *,
    backend: str = "",
    reason: str = "",
) -> Any:
    """Lazy provision: first need creates handle; conversational path must not call.

    Args:
        session_id: session / project id.
        backend: optional backend override.
        reason: why provision was triggered (telemetry only).

    Returns:
        infra ExecHandle.
    """
    sid = (session_id or "").strip()
    be = (backend or default_exec_backend()).strip()
    mgr = _manager()
    first = not (sid and mgr.has_session_handle(sid))
    handle = mgr.ensure_handle(sid, backend=be, labels={"reason": reason or "ensure"})
    if sid and first:
        _session_markers.setdefault(sid, {})["first_provision_at"] = time.perf_counter()
        _session_markers[sid]["backend"] = handle.backend
        _session_markers[sid]["is_remote"] = bool(handle.is_remote)
        _log.debug(
            "exec lazy provision session=%s backend=%s remote=%s reason=%s",
            sid,
            handle.backend,
            handle.is_remote,
            reason,
        )
    return handle


def execute_via_handle(
    handle: Any,
    command: str,
    input_data: Optional[Dict[str, Any]] = None,
) -> Any:
    """Execute through infra manager; maps sandbox_dead for callers.

    Args:
        handle: ExecHandle.
        command: command name.
        input_data: payload.

    Returns:
        ExecCommandResult.
    """
    result = _manager().execute(handle, command, input_data)
    dead, reason = map_sandbox_dead(result)
    if dead:
        sid = str(getattr(handle, "session_id", "") or "").strip()
        if sid:
            try:
                from core.harness.observability.failure_attribution import (
                    record_session_failure_attribution,
                )

                record_session_failure_attribution(
                    sid,
                    error_message=str(getattr(result, "error", "") or reason),
                    failover_reason=reason or "sandbox_dead",
                    error_code=str(getattr(result, "error_code", "") or "EXEC002"),
                )
            except Exception:
                _log.debug("record sandbox_dead attribution failed", exc_info=True)
    return result


def teardown_handle(handle: Any) -> None:
    """Teardown handle via infra manager.

    Args:
        handle: ExecHandle or id.
    """
    try:
        _manager().teardown(handle)
    except Exception:
        _log.debug("teardown failed", exc_info=True)


def session_ttft_markers(session_id: str) -> Dict[str, Any]:
    """Return TTFT-related markers for a session (Q6 fixture).

    Args:
        session_id: session id.

    Returns:
        Dict with first_token_at / first_provision_at / deltas when available.
    """
    sid = (session_id or "").strip()
    raw = dict(_session_markers.get(sid) or {})
    ft = raw.get("first_token_at")
    fp = raw.get("first_provision_at")
    out: Dict[str, Any] = {
        "backend": raw.get("backend"),
        "is_remote": raw.get("is_remote"),
        "first_token_at": ft,
        "first_provision_at": fp,
    }
    if isinstance(ft, float) and isinstance(fp, float):
        # positive ⇒ provision after first token (desired lazy path)
        out["provision_minus_first_token_s"] = fp - ft
    return out


def _clear_session_markers(session_id: str = "") -> None:
    """Clear TTFT markers (tests / teardown).

    Args:
        session_id: specific session or empty to clear all.
    """
    if session_id:
        _session_markers.pop(session_id, None)
    else:
        _session_markers.clear()


def map_sandbox_dead(result: Any) -> Tuple[bool, str]:
    """Map execute result to (is_dead, failover_reason_value).

    Args:
        result: ExecCommandResult-like.

    Returns:
        (True, \"sandbox_dead\") if hand died; else (False, \"\").
    """
    err = getattr(result, "error", None) or ""
    code = getattr(result, "error_code", None) or ""
    if err == "sandbox_dead" or code == "EXEC002":
        # Phase G: attribute hand-layer death (session/brain/hand/provider)
        try:
            from core.harness.observability.failure_attribution import attribute_failure

            attr = attribute_failure(
                str(err),
                failover_reason="sandbox_dead",
                error_code=str(code or "EXEC002"),
            )
            _log.debug("sandbox_dead attributed layer=%s", attr.get("layer"))
        except Exception:
            _log.debug("sandbox_dead attribution skipped", exc_info=True)
        return True, "sandbox_dead"
    return False, ""
