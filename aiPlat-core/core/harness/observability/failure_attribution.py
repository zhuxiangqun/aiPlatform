"""Phase G — failure attribution (session / brain / hand / provider).

Non-goals: full OTEL export; UI dashboard productization.
Entry: ``attribute_failure`` / ``aggregate_failure_domains``.
Reuses stall domains (llm/tool/policy) + FailoverReason; no third taxonomy file.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

_log = logging.getLogger("aiplat.failure_attribution")

# Cattle failure layers (Managed Agents / Phase G acceptance vocabulary)
FAILURE_LAYERS = frozenset({"session", "brain", "hand", "provider"})

_STALL_TO_LAYER = {
    "llm": "provider",  # model/provider path by default
    "tool": "hand",
    "policy": "brain",  # policy/HITL decisions live with brain loop
}

_REASON_TO_LAYER = {
    "sandbox_dead": "hand",
    "rate_limit": "provider",
    "model_unavailable": "provider",
    "timeout": "provider",
    "policy_denied": "brain",
    "needs_clarification": "session",
}


def attribute_failure(
    error_message: str = "",
    *,
    stall_domain: str = "",
    failover_reason: str = "",
    error_code: str = "",
    trace_id: str = "",
) -> Dict[str, Any]:
    """Attribute one failure to stall domain + cattle layer.

    Args:
        error_message: free-text error.
        stall_domain: optional llm/tool/policy override.
        failover_reason: FailoverReason value or sandbox_dead.
        error_code: infra/core error code (e.g. EXEC002, TL005).
        trace_id: syscall/infra span id when known.

    Returns:
        Dict with stall_domain, layer, trace_id, reason, error_code.
    """
    reason = (failover_reason or "").strip()
    code = (error_code or "").strip()
    domain = (stall_domain or "").strip().lower()

    if not domain:
        if reason == "sandbox_dead" or code in {"EXEC002", "TL005"}:
            domain = "tool"
        else:
            try:
                from core.harness.execution.session_events import stall_domain_for_error

                domain = stall_domain_for_error(error_message) or ""
            except Exception:
                domain = ""

    layer = ""
    if reason in _REASON_TO_LAYER:
        layer = _REASON_TO_LAYER[reason]
    elif code in {"EXEC002", "TL005"}:
        layer = "hand"
    elif domain in _STALL_TO_LAYER:
        layer = _STALL_TO_LAYER[domain]
    elif "sandbox" in (error_message or "").lower():
        layer = "hand"
        domain = domain or "tool"
    else:
        layer = "brain" if domain == "policy" else ("provider" if domain == "llm" else "session")

    if layer not in FAILURE_LAYERS:
        layer = "session"

    return {
        "stall_domain": domain or "",
        "layer": layer,
        "trace_id": (trace_id or "").strip(),
        "reason": reason,
        "error_code": code,
        "error": (error_message or "")[:500],
    }


def aggregate_failure_domains(
    session_id: str,
    *,
    run_id: str = "",
    limit: int = 200,
) -> Dict[str, Any]:
    """Aggregate failure-domain counts from session event payloads (Phase G).

    Args:
        session_id: session / project_id.
        run_id: optional run filter.
        limit: max events to scan.

    Returns:
        Dict with by_stall, by_layer, total, samples.
    """
    by_stall: Dict[str, int] = {}
    by_layer: Dict[str, int] = {}
    samples: List[Dict[str, Any]] = []
    sid = (session_id or "").strip()
    if not sid:
        return {"by_stall": {}, "by_layer": {}, "total": 0, "samples": []}

    try:
        from core.harness.execution.session_events import get_events
    except Exception:
        return {"by_stall": {}, "by_layer": {}, "total": 0, "samples": []}

    events = get_events(sid, offset=0, limit=limit, run_id=run_id, include_non_progress=True)
    for ev in events:
        payload = ev.payload if isinstance(ev.payload, dict) else {}
        err = str(
            payload.get("error")
            or payload.get("error_message")
            or payload.get("message")
            or ""
        )
        has_attr = bool(payload.get("failure_layer") or payload.get("stall_domain"))
        if not err and not has_attr and ev.event_type not in {
            "pipeline_failed",
            "stage_failed",
            "session_failure_attributed",
        }:
            continue
        attr = attribute_failure(
            err,
            stall_domain=str(payload.get("stall_domain") or ""),
            failover_reason=str(payload.get("failover_reason") or payload.get("reason") or ""),
            error_code=str(payload.get("error_code") or ""),
            trace_id=str(payload.get("trace_id") or ""),
        )
        if payload.get("failure_layer"):
            attr["layer"] = str(payload.get("failure_layer"))
        sd = attr.get("stall_domain") or "unknown"
        ly = attr.get("layer") or "session"
        by_stall[sd] = by_stall.get(sd, 0) + 1
        by_layer[ly] = by_layer.get(ly, 0) + 1
        if len(samples) < 10:
            samples.append(
                {
                    "seq": ev.seq,
                    "event_type": ev.event_type,
                    "stall_domain": sd,
                    "layer": ly,
                    "trace_id": attr.get("trace_id") or "",
                }
            )

    return {
        "by_stall": by_stall,
        "by_layer": by_layer,
        "total": sum(by_stall.values()),
        "samples": samples,
        "session_id": sid,
    }


def record_session_failure_attribution(
    session_id: str,
    *,
    error_message: str = "",
    stall_domain: str = "",
    failover_reason: str = "",
    error_code: str = "",
    trace_id: str = "",
    run_id: str = "",
) -> Dict[str, Any]:
    """Emit a non-progress attribution event onto the session log.

    Args:
        session_id: session id.
        error_message: error text.
        stall_domain: optional stall override.
        failover_reason: failover reason string.
        error_code: error code.
        trace_id: trace id.
        run_id: optional run id.

    Returns:
        Attribution dict (also written to session events when possible).
    """
    attr = attribute_failure(
        error_message,
        stall_domain=stall_domain,
        failover_reason=failover_reason,
        error_code=error_code,
        trace_id=trace_id,
    )
    try:
        from core.harness.execution.session_events import emit_session_event

        emit_session_event(
            session_id=session_id,
            run_id=run_id,
            event_type="session_failure_attributed",
            payload={
                **attr,
                "failure_layer": attr.get("layer"),
                "failover_reason": attr.get("reason"),
            },
            non_progress=True,
        )
    except Exception:
        # Best-effort: attribution still returned to caller
        _log.debug("emit session_failure_attributed failed", exc_info=True)
    return attr
