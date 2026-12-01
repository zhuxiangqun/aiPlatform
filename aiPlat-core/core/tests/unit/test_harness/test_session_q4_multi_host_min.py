"""Q4 multi-host-min：双 host_id + Redis lease 模拟跨机 cattle。

非目标：不启真实双机；不宣称 Redis Cluster；不宣称 Q4 达标。
"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

import pytest


class _FakeRedis:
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
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)
    yield fake
    monkeypatch.delenv("AIPLAT_SESSION_LEASE_BACKEND", raising=False)


def test_q4_multi_host_min_conflict_across_host_ids(redis_lease, monkeypatch):
    from core.harness.execution.session_lease import (
        SessionWriterConflict,
        acquire_session_writer,
        release_session_writer,
        session_writer_holder,
    )

    monkeypatch.setenv("AIPLAT_HOST_ID", "host-a")
    a = acquire_session_writer("sess_mh", worker_id="w-a", ttl_s=60)
    assert a["backend"] == "redis"
    assert a["host_id"] == "host-a"

    monkeypatch.setenv("AIPLAT_HOST_ID", "host-b")
    with pytest.raises(SessionWriterConflict) as ei:
        acquire_session_writer("sess_mh", worker_id="w-b", ttl_s=60)
    assert ei.value.holder.get("host_id") == "host-a"

    release_session_writer("sess_mh", worker_id="w-a")
    assert session_writer_holder("sess_mh") is None

    b = acquire_session_writer("sess_mh", worker_id="w-b", ttl_s=60)
    assert b["host_id"] == "host-b"
    release_session_writer("sess_mh", worker_id="w-b")
