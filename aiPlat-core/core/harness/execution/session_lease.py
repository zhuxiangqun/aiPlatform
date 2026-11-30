"""Phase E2 — single-writer lease per session (anti dual-write).

Non-goals: distributed consensus / Redis; file lease under AIPLAT_HOME is enough
for same-host multi-worker cattle. Entry: ``acquire_session_writer`` /
``release_session_writer`` / ``session_writer_holder``.
"""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

_log = logging.getLogger("aiplat.session_lease")

DEFAULT_TTL_S = 120.0


class SessionWriterConflict(RuntimeError):
    """Raised when another worker still holds the session writer lease."""

    def __init__(self, session_id: str, holder: Dict[str, Any]):
        """Initialize conflict error.

        Args:
            session_id: contested session.
            holder: current lease payload.
        """
        self.session_id = session_id
        self.holder = dict(holder or {})
        super().__init__(
            f"session_writer_conflict session={session_id!r} "
            f"holder={self.holder.get('worker_id')!r}"
        )


def _lease_dir() -> Path:
    home = os.environ.get("AIPLAT_HOME") or str(Path.home() / ".aiplat")
    d = Path(home) / "session_leases"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _lease_path(session_id: str) -> Path:
    # Why: flatten path separators so session ids stay single-file keys
    safe = (session_id or "").strip().replace("/", "_").replace("\\", "_")
    if not safe:
        raise ValueError("session_id is required")
    return _lease_dir() / f"{safe}.json"


def _read(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        _log.debug("read lease failed path=%s", path, exc_info=True)
        return None


def _write(path: Path, payload: Dict[str, Any]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=0), encoding="utf-8")
    os.replace(tmp, path)


def _expired(payload: Dict[str, Any], *, now: float) -> bool:
    exp = float(payload.get("expires_at") or 0.0)
    return exp <= now


def session_writer_holder(session_id: str) -> Optional[Dict[str, Any]]:
    """Return current non-expired lease holder, or None.

    Args:
        session_id: session / project_id.
    """
    path = _lease_path(session_id)
    data = _read(path)
    if not data:
        return None
    if _expired(data, now=time.time()):
        return None
    return data


def acquire_session_writer(
    session_id: str,
    *,
    worker_id: str = "",
    ttl_s: float = DEFAULT_TTL_S,
    steal_if_expired: bool = True,
) -> Dict[str, Any]:
    """Acquire exclusive writer lease for a session.

    Args:
        session_id: session / project_id.
        worker_id: opaque worker identity; auto-generated when empty.
        ttl_s: lease time-to-live seconds.
        steal_if_expired: take over when prior lease expired.

    Returns:
        Lease payload (worker_id, expires_at, …).

    Raises:
        SessionWriterConflict: another live writer holds the lease.
        ValueError: empty session_id.
    """
    sid = (session_id or "").strip()
    if not sid:
        raise ValueError("session_id is required")
    wid = (worker_id or "").strip() or f"worker-{uuid.uuid4().hex[:12]}"
    now = time.time()
    ttl = max(5.0, float(ttl_s or DEFAULT_TTL_S))
    path = _lease_path(sid)
    existing = _read(path)
    if existing and not _expired(existing, now=now):
        if str(existing.get("worker_id") or "") == wid:
            # renew same worker
            existing["expires_at"] = now + ttl
            existing["renewed_at"] = now
            _write(path, existing)
            return existing
        raise SessionWriterConflict(sid, existing)
    if existing and not steal_if_expired and not _expired(existing, now=now):
        raise SessionWriterConflict(sid, existing)

    payload = {
        "session_id": sid,
        "worker_id": wid,
        "acquired_at": now,
        "renewed_at": now,
        "expires_at": now + ttl,
        "ttl_s": ttl,
    }
    _write(path, payload)
    _log.debug("acquired session writer lease session=%s worker=%s", sid, wid)
    return payload


def release_session_writer(session_id: str, *, worker_id: str = "") -> bool:
    """Release lease if held by worker_id (or any holder when worker_id empty).

    Args:
        session_id: session id.
        worker_id: must match holder when provided.

    Returns:
        True if file removed / no longer held.
    """
    sid = (session_id or "").strip()
    if not sid:
        return False
    path = _lease_path(sid)
    data = _read(path)
    if not data:
        return True
    wid = (worker_id or "").strip()
    if wid and str(data.get("worker_id") or "") != wid:
        return False
    try:
        path.unlink(missing_ok=True)  # type: ignore[call-arg]
    except TypeError:
        # py<3.8 compat not needed; still guard
        if path.exists():
            path.unlink()
    except Exception:
        _log.debug("release lease failed session=%s", sid, exc_info=True)
        return False
    return True


def renew_session_writer(
    session_id: str,
    *,
    worker_id: str,
    ttl_s: float = DEFAULT_TTL_S,
) -> Dict[str, Any]:
    """Renew an existing lease for the same worker.

    Args:
        session_id: session id.
        worker_id: must match current holder.
        ttl_s: new TTL.

    Returns:
        Renewed lease payload.

    Raises:
        SessionWriterConflict: not holder or missing lease.
    """
    return acquire_session_writer(
        session_id,
        worker_id=worker_id,
        ttl_s=ttl_s,
        steal_if_expired=False,
    )
