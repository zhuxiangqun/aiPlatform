"""Phase E2 — single-writer lease per session (anti dual-write).

Backends:
  - ``file`` (default): ``~/.aiplat/session_leases/`` — same-host multi-worker.
  - ``redis``: cross-host via ``AIPLAT_SESSION_LEASE_BACKEND=redis`` + URL.
  - Redis Cluster：``AIPLAT_SESSION_LEASE_REDIS_CLUSTER=1`` 时用 ``RedisCluster``（单键 SET NX）。

Entry: ``acquire_session_writer`` / ``release_session_writer`` / ``session_writer_holder``.
Non-goals: Redlock / 跨槽多键事务；Redis 为 best-effort TTL lease。
"""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional, Protocol

_log = logging.getLogger("aiplat.session_lease")

DEFAULT_TTL_S = 120.0
ENV_BACKEND = "AIPLAT_SESSION_LEASE_BACKEND"
ENV_REDIS_URL = "AIPLAT_SESSION_LEASE_REDIS_URL"
ENV_CACHE_REDIS_URL = "AIPLAT_CACHE_REDIS_URL"
ENV_REDIS_CLUSTER = "AIPLAT_SESSION_LEASE_REDIS_CLUSTER"
_REDIS_KEY_PREFIX = "aiplat:session_lease:"

# Test seam: inject a redis-like client (set/get/delete with nx/ex).
_redis_override: Any = None
_redis_client: Any = None  # None=untried, False=failed, else client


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


class _RedisLike(Protocol):
    """Minimal redis sync surface used by the lease backend."""

    def get(self, name: str) -> Any: ...

    def set(
        self,
        name: str,
        value: Any,
        ex: Optional[int] = None,
        nx: bool = False,
        xx: bool = False,
    ) -> Any: ...

    def delete(self, *names: str) -> Any: ...


def _host_id() -> str:
    """本机 host 标识（跨机 cattle 诊断）。

    Returns:
        ``AIPLAT_HOST_ID`` 或 hostname。
    """
    env = (os.environ.get("AIPLAT_HOST_ID") or "").strip()
    if env:
        return env
    try:
        import socket

        return socket.gethostname() or "unknown-host"
    except Exception:
        return "unknown-host"


def lease_backend() -> str:
    """Resolve active lease backend id.

    Returns:
        ``file`` or ``redis``.

    Notes:
        ``AIPLAT_PROFILE=production`` 或 ``AIPLAT_SESSION_LEASE_REQUIRE_REDIS=1``
        时强制 redis（可用 ``AIPLAT_SESSION_LEASE_ALLOW_FILE=1`` 紧急豁免）。
    """
    raw = (os.environ.get(ENV_BACKEND) or "").strip().lower()
    allow_file = (os.environ.get("AIPLAT_SESSION_LEASE_ALLOW_FILE") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    profile = (os.environ.get("AIPLAT_PROFILE") or "").strip().lower()
    require = (os.environ.get("AIPLAT_SESSION_LEASE_REQUIRE_REDIS") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    # 为什么：Q1 — 生产多机 cattle 禁止静默落到同机 file lease
    if not allow_file and (profile == "production" or require):
        return "redis"
    if raw in {"redis", "remote"}:
        return "redis"
    if raw in {"", "file", "local"}:
        return "file"
    return "file"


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


def _redis_key(session_id: str) -> str:
    safe = (session_id or "").strip().replace("/", "_").replace("\\", "_")
    if not safe:
        raise ValueError("session_id is required")
    return f"{_REDIS_KEY_PREFIX}{safe}"


def _redis_url() -> str:
    return (
        (os.environ.get(ENV_REDIS_URL) or "").strip()
        or (os.environ.get(ENV_CACHE_REDIS_URL) or "").strip()
        or "redis://localhost:6379/0"
    )


def _redis_cluster_mode() -> bool:
    """是否走 Redis Cluster 客户端。

    Returns:
        True 当 ``AIPLAT_SESSION_LEASE_REDIS_CLUSTER`` 为真值。
    """
    return (os.environ.get(ENV_REDIS_CLUSTER) or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
        "cluster",
    }


def _get_redis() -> _RedisLike:
    """Lazy sync redis client; fail-closed when backend=redis.

    Returns:
        Redis-like client（standalone 或 Cluster）。

    Raises:
        RuntimeError: cannot connect / import redis.
    """
    global _redis_client
    if _redis_override is not None:
        return _redis_override
    if _redis_client is False:
        raise RuntimeError("session_lease redis unavailable")
    if _redis_client is not None:
        return _redis_client
    try:
        import redis  # type: ignore
        from urllib.parse import urlparse

        url = _redis_url()
        if _redis_cluster_mode():
            # 为什么：Cluster 会 MOVED；standalone 客户端无法跟跳，须 RedisCluster
            parsed = urlparse(url)
            host = parsed.hostname or "127.0.0.1"
            port = int(parsed.port or 6379)
            from redis.cluster import RedisCluster  # type: ignore

            client = RedisCluster(
                host=host,
                port=port,
                decode_responses=True,
                socket_connect_timeout=2.0,
            )
        else:
            client = redis.Redis.from_url(url, decode_responses=True)
        client.ping()
        _redis_client = client
        return client
    except Exception as e:
        _redis_client = False
        _log.warning("session_lease redis connect failed: %s", e)
        raise RuntimeError(f"session_lease redis unavailable: {e}") from e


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


def _decode_payload(raw: Any) -> Optional[Dict[str, Any]]:
    if raw is None:
        return None
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", errors="replace")
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except Exception:
            return None
    return None


def session_writer_holder(session_id: str) -> Optional[Dict[str, Any]]:
    """Return current non-expired lease holder, or None.

    Args:
        session_id: session / project_id.
    """
    if lease_backend() == "redis":
        return _redis_holder(session_id)
    path = _lease_path(session_id)
    data = _read(path)
    if not data:
        return None
    if _expired(data, now=time.time()):
        return None
    return data


def _redis_holder(session_id: str) -> Optional[Dict[str, Any]]:
    r = _get_redis()
    return _decode_payload(r.get(_redis_key(session_id)))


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
        steal_if_expired: take over when prior lease expired (file backend).

    Returns:
        Lease payload (worker_id, expires_at, …).

    Raises:
        SessionWriterConflict: another live writer holds the lease.
        ValueError: empty session_id.
        RuntimeError: redis backend selected but unavailable.
    """
    if lease_backend() == "redis":
        return _redis_acquire(
            session_id, worker_id=worker_id, ttl_s=ttl_s, steal_if_expired=steal_if_expired
        )
    return _file_acquire(
        session_id, worker_id=worker_id, ttl_s=ttl_s, steal_if_expired=steal_if_expired
    )


def _file_acquire(
    session_id: str,
    *,
    worker_id: str,
    ttl_s: float,
    steal_if_expired: bool,
) -> Dict[str, Any]:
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
        "host_id": _host_id(),
        "acquired_at": now,
        "renewed_at": now,
        "expires_at": now + ttl,
        "ttl_s": ttl,
        "backend": "file",
    }
    _write(path, payload)
    _log.debug("acquired session writer lease session=%s worker=%s", sid, wid)
    return payload


def _redis_acquire(
    session_id: str,
    *,
    worker_id: str,
    ttl_s: float,
    steal_if_expired: bool,
) -> Dict[str, Any]:
    sid = (session_id or "").strip()
    if not sid:
        raise ValueError("session_id is required")
    wid = (worker_id or "").strip() or f"worker-{uuid.uuid4().hex[:12]}"
    now = time.time()
    ttl = max(5.0, float(ttl_s or DEFAULT_TTL_S))
    ex = int(max(5, round(ttl)))
    key = _redis_key(sid)
    r = _get_redis()
    existing = _decode_payload(r.get(key))
    if existing:
        if not _expired(existing, now=now):
            if str(existing.get("worker_id") or "") == wid:
                existing["expires_at"] = now + ttl
                existing["renewed_at"] = now
                existing["ttl_s"] = ttl
                existing["backend"] = "redis"
                existing["host_id"] = _host_id()
                r.set(key, json.dumps(existing, ensure_ascii=False), ex=ex)
                return existing
            raise SessionWriterConflict(sid, existing)
        if not steal_if_expired:
            raise SessionWriterConflict(sid, existing)

    payload = {
        "session_id": sid,
        "worker_id": wid,
        "host_id": _host_id(),
        "acquired_at": now,
        "renewed_at": now,
        "expires_at": now + ttl,
        "ttl_s": ttl,
        "backend": "redis",
    }
    raw = json.dumps(payload, ensure_ascii=False)
    # Why: NX prevents two hosts from both believing they acquired the lease.
    ok = r.set(key, raw, nx=True, ex=ex)
    if ok:
        _log.debug("acquired redis session lease session=%s worker=%s", sid, wid)
        return payload
    # Lost race — read winner
    winner = _decode_payload(r.get(key)) or {}
    if str(winner.get("worker_id") or "") == wid:
        winner["expires_at"] = now + ttl
        winner["renewed_at"] = now
        winner["backend"] = "redis"
        r.set(key, json.dumps(winner, ensure_ascii=False), ex=ex)
        return winner
    raise SessionWriterConflict(sid, winner)


def release_session_writer(session_id: str, *, worker_id: str = "") -> bool:
    """Release lease if held by worker_id (or any holder when worker_id empty).

    Args:
        session_id: session id.
        worker_id: must match holder when provided.

    Returns:
        True if file removed / no longer held.
    """
    if lease_backend() == "redis":
        return _redis_release(session_id, worker_id=worker_id)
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
        if path.exists():
            path.unlink()
    except Exception:
        _log.debug("release lease failed session=%s", sid, exc_info=True)
        return False
    return True


def _redis_release(session_id: str, *, worker_id: str = "") -> bool:
    sid = (session_id or "").strip()
    if not sid:
        return False
    r = _get_redis()
    key = _redis_key(sid)
    data = _decode_payload(r.get(key))
    if not data:
        return True
    wid = (worker_id or "").strip()
    if wid and str(data.get("worker_id") or "") != wid:
        return False
    r.delete(key)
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
