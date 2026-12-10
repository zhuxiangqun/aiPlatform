"""Q1 local-redis-min：本机 ephemeral redis-server 验真租约。

非目标：不宣称 Redis Cluster；无 redis-server 时 skip。
"""

from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import time
from pathlib import Path

import pytest


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = int(s.getsockname()[1])
    s.close()
    return port


def _redis_server_bin() -> str:
    return shutil.which("redis-server") or ""


pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def local_redis():
    """启动本机临时 redis-server；无二进制则 skip 整组。"""
    bin_path = _redis_server_bin()
    if not bin_path:
        pytest.skip("redis-server not installed on this host")
    port = _free_port()
    conf = Path(os.environ.get("TMPDIR") or "/tmp") / f"aiplat_q1_redis_{port}.conf"
    conf.write_text(
        "\n".join(
            [
                f"port {port}",
                "bind 127.0.0.1",
                "daemonize no",
                "save \"\"",
                "appendonly no",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    proc = subprocess.Popen(
        [bin_path, str(conf)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"redis://127.0.0.1:{port}/0"
    # wait ready
    import redis as redis_mod

    deadline = time.time() + 10.0
    client = redis_mod.Redis.from_url(url, decode_responses=True)
    while time.time() < deadline:
        try:
            if client.ping():
                break
        except Exception:
            time.sleep(0.05)
    else:
        proc.kill()
        pytest.skip("ephemeral redis-server failed to become ready")
    yield {"url": url, "port": port, "pid": proc.pid}
    try:
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    try:
        conf.unlink(missing_ok=True)
    except Exception:
        pass


@pytest.fixture()
def real_redis_lease(local_redis, monkeypatch):
    from core.harness.execution import session_lease as sl

    monkeypatch.setenv("AIPLAT_SESSION_LEASE_BACKEND", "redis")
    monkeypatch.setenv("AIPLAT_SESSION_LEASE_REDIS_URL", local_redis["url"])
    monkeypatch.setenv("AIPLAT_HOST_ID", "dev-local-redis")
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)
    monkeypatch.delenv("AIPLAT_SESSION_LEASE_ALLOW_FILE", raising=False)
    monkeypatch.setattr(sl, "_redis_override", None)
    monkeypatch.setattr(sl, "_redis_client", None)
    yield local_redis
    monkeypatch.setattr(sl, "_redis_client", None)
    monkeypatch.setattr(sl, "_redis_override", None)


@pytest.mark.integration
def test_q1_local_redis_min_acquire_conflict_release(real_redis_lease):
    from core.harness.execution.session_lease import (
        SessionWriterConflict,
        acquire_session_writer,
        release_session_writer,
        session_writer_holder,
    )

    a = acquire_session_writer("sess_local_redis", worker_id="w1", ttl_s=30)
    assert a["backend"] == "redis"
    assert a.get("host_id") == "dev-local-redis"
    with pytest.raises(SessionWriterConflict):
        acquire_session_writer("sess_local_redis", worker_id="w2", ttl_s=30)
    assert release_session_writer("sess_local_redis", worker_id="w1") is True
    assert session_writer_holder("sess_local_redis") is None
    b = acquire_session_writer("sess_local_redis", worker_id="w2", ttl_s=30)
    assert b["worker_id"] == "w2"
    release_session_writer("sess_local_redis", worker_id="w2")
