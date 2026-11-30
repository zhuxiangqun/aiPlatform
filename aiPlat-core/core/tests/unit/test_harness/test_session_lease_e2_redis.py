"""E2-redis: cross-host session writer lease via redis-like backend."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

import pytest


class _FakeRedis:
    """Minimal sync redis stand-in (get/set nx|xx|ex + delete)."""

    def __init__(self) -> None:
        self._kv: Dict[str, str] = {}
        self._exp: Dict[str, float] = {}

    def _purge(self, name: str) -> None:
        exp = self._exp.get(name)
        if exp is not None and exp <= time.time():
            self._kv.pop(name, None)
            self._exp.pop(name, None)

    def get(self, name: str) -> Optional[str]:
        self._purge(name)
        return self._kv.get(name)

    def set(
        self,
        name: str,
        value: Any,
        ex: Optional[int] = None,
        nx: bool = False,
        xx: bool = False,
    ) -> Any:
        self._purge(name)
        exists = name in self._kv
        if nx and exists:
            return None
        if xx and not exists:
            return None
        self._kv[name] = value if isinstance(value, str) else str(value)
        if ex is not None:
            self._exp[name] = time.time() + int(ex)
        else:
            self._exp.pop(name, None)
        return True

    def delete(self, *names: str) -> int:
        n = 0
        for name in names:
            if name in self._kv:
                self._kv.pop(name, None)
                self._exp.pop(name, None)
                n += 1
        return n


@pytest.fixture()
def redis_lease(monkeypatch):
    from core.harness.execution import session_lease as sl

    fake = _FakeRedis()
    monkeypatch.setattr(sl, "_redis_override", fake)
    monkeypatch.setattr(sl, "_redis_client", None)
    monkeypatch.setenv("AIPLAT_SESSION_LEASE_BACKEND", "redis")
    yield fake
    monkeypatch.delenv("AIPLAT_SESSION_LEASE_BACKEND", raising=False)


def test_redis_acquire_conflict_and_release(redis_lease):
    from core.harness.execution.session_lease import (
        SessionWriterConflict,
        acquire_session_writer,
        release_session_writer,
        session_writer_holder,
    )

    a = acquire_session_writer("sess_redis", worker_id="w1", ttl_s=30)
    assert a["backend"] == "redis"
    assert session_writer_holder("sess_redis")["worker_id"] == "w1"

    with pytest.raises(SessionWriterConflict):
        acquire_session_writer("sess_redis", worker_id="w2", ttl_s=30)

    assert release_session_writer("sess_redis", worker_id="w1") is True
    assert session_writer_holder("sess_redis") is None
    b = acquire_session_writer("sess_redis", worker_id="w2", ttl_s=30)
    assert b["worker_id"] == "w2"
    release_session_writer("sess_redis", worker_id="w2")


def test_redis_same_worker_renew(redis_lease):
    from core.harness.execution.session_lease import (
        acquire_session_writer,
        release_session_writer,
    )

    a = acquire_session_writer("sess_ren", worker_id="w1", ttl_s=30)
    b = acquire_session_writer("sess_ren", worker_id="w1", ttl_s=60)
    assert b["worker_id"] == "w1"
    assert float(b["ttl_s"]) == 60.0
    assert float(b["expires_at"]) >= float(a["expires_at"])
    release_session_writer("sess_ren", worker_id="w1")


def test_redis_nx_race_second_loses(redis_lease):
    """Two acquire attempts: second sees NX failure → conflict."""
    from core.harness.execution.session_lease import (
        SessionWriterConflict,
        acquire_session_writer,
        release_session_writer,
    )

    acquire_session_writer("sess_race", worker_id="w1", ttl_s=30)
    with pytest.raises(SessionWriterConflict) as ei:
        acquire_session_writer("sess_race", worker_id="w2", ttl_s=30)
    assert ei.value.holder.get("worker_id") == "w1"
    release_session_writer("sess_race", worker_id="w1")


def test_redis_unavailable_fail_closed(monkeypatch):
    from core.harness.execution import session_lease as sl

    monkeypatch.setenv("AIPLAT_SESSION_LEASE_BACKEND", "redis")
    monkeypatch.setenv("AIPLAT_SESSION_LEASE_REDIS_URL", "redis://127.0.0.1:1/0")
    monkeypatch.setattr(sl, "_redis_override", None)
    monkeypatch.setattr(sl, "_redis_client", None)
    with pytest.raises(RuntimeError, match="redis unavailable"):
        sl.acquire_session_writer("sess_down", worker_id="w1", ttl_s=30)
