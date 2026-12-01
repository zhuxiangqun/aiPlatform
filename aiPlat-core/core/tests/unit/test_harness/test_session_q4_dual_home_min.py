"""Q4 dual-home-min：双进程 + 双 HOST_ID + 共享 ephemeral Redis（同机模拟跨机）。

非目标：不启第二台物理机；不宣称 Redis Cluster / Q4 达标。
"""

from __future__ import annotations

import json
import multiprocessing as mp
import os
import shutil
import signal
import socket
import subprocess
import time
from pathlib import Path
from typing import Any, Dict

import pytest


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = int(s.getsockname()[1])
    s.close()
    return port


def _q4_dual_home_worker(
    home: str,
    host_id: str,
    redis_url: str,
    session_id: str,
    ready_path: str,
    die_path: str,
    done_path: str,
    result_path: str,
) -> None:
    os.environ["AIPLAT_HOME"] = home
    os.environ["AIPLAT_HOST_ID"] = host_id
    os.environ["AIPLAT_SESSION_LEASE_BACKEND"] = "redis"
    os.environ["AIPLAT_SESSION_LEASE_REDIS_URL"] = redis_url
    os.environ.pop("AIPLAT_PROFILE", None)
    os.environ.pop("AIPLAT_SESSION_LEASE_ALLOW_FILE", None)

    import core.harness.execution.session_lease as sl

    sl._redis_override = None
    sl._redis_client = None

    from core.harness.execution.session_lease import (
        SessionWriterConflict,
        acquire_session_writer,
        release_session_writer,
    )

    out: Dict[str, Any] = {"host_id": host_id, "ok": False}
    try:
        lease = acquire_session_writer(session_id, worker_id=f"w-{host_id}", ttl_s=60)
        out["acquired"] = True
        out["lease_host_id"] = lease.get("host_id")
        Path(ready_path).write_text(host_id, encoding="utf-8")
        deadline = time.time() + 30.0
        while time.time() < deadline and not Path(die_path).is_file():
            time.sleep(0.05)
        release_session_writer(session_id, worker_id=f"w-{host_id}")
        out["released"] = True
        out["ok"] = True
    except SessionWriterConflict as e:
        out["conflict"] = True
        out["holder"] = dict(e.holder or {})
        out["ok"] = True
        Path(ready_path).write_text(f"conflict:{host_id}", encoding="utf-8")
    except Exception as e:
        out["error"] = f"{type(e).__name__}:{e}"
    Path(result_path).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    Path(done_path).write_text("1", encoding="utf-8")


@pytest.fixture(scope="module")
def shared_redis():
    bin_path = shutil.which("redis-server")
    if not bin_path:
        pytest.skip("redis-server not installed")
    port = _free_port()
    conf = Path(os.environ.get("TMPDIR") or "/tmp") / f"aiplat_q4_redis_{port}.conf"
    conf.write_text(
        f"port {port}\nbind 127.0.0.1\ndaemonize no\nsave \"\"\nappendonly no\n",
        encoding="utf-8",
    )
    proc = subprocess.Popen(
        [bin_path, str(conf)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"redis://127.0.0.1:{port}/0"
    import redis as redis_mod

    client = redis_mod.Redis.from_url(url, decode_responses=True)
    deadline = time.time() + 10.0
    while time.time() < deadline:
        try:
            if client.ping():
                break
        except Exception:
            time.sleep(0.05)
    else:
        proc.kill()
        pytest.skip("shared redis not ready")
    yield url
    try:
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    conf.unlink(missing_ok=True)


@pytest.mark.integration
def test_q4_dual_home_min_cross_host_conflict(shared_redis, tmp_path):
    """host-a 持锁 → host-b 冲突 → a 释放 → b 获锁。"""
    redis_url = shared_redis
    home_a = tmp_path / "home_a"
    home_b = tmp_path / "home_b"
    home_a.mkdir()
    home_b.mkdir()
    session_id = "sess_dual_home"
    flags = tmp_path / "flags"
    flags.mkdir()

    ready_a = flags / "ready_a"
    die_a = flags / "die_a"
    done_a = flags / "done_a"
    result_a = flags / "result_a.json"
    ready_b = flags / "ready_b"
    done_b = flags / "done_b"
    result_b = flags / "result_b.json"

    ctx = mp.get_context("spawn")
    p_a = ctx.Process(
        target=_q4_dual_home_worker,
        args=(
            str(home_a),
            "host-a",
            redis_url,
            session_id,
            str(ready_a),
            str(die_a),
            str(done_a),
            str(result_a),
        ),
        daemon=True,
    )
    p_a.start()
    try:
        deadline = time.time() + 20.0
        while time.time() < deadline and not ready_a.is_file():
            time.sleep(0.05)
        assert ready_a.is_file(), "host-a did not acquire"

        p_b = ctx.Process(
            target=_q4_dual_home_worker,
            args=(
                str(home_b),
                "host-b",
                redis_url,
                session_id,
                str(ready_b),
                str(flags / "die_b_unused"),
                str(done_b),
                str(result_b),
            ),
            daemon=True,
        )
        p_b.start()
        deadline = time.time() + 20.0
        while time.time() < deadline and not done_b.is_file():
            time.sleep(0.05)
        assert done_b.is_file()
        p_b.join(timeout=10)
        rb = json.loads(result_b.read_text(encoding="utf-8"))
        assert rb.get("conflict") is True
        assert rb.get("holder", {}).get("host_id") == "host-a"

        die_a.write_text("1", encoding="utf-8")
        deadline = time.time() + 20.0
        while time.time() < deadline and not done_a.is_file():
            time.sleep(0.05)
        assert done_a.is_file()
        p_a.join(timeout=10)
        ra = json.loads(result_a.read_text(encoding="utf-8"))
        assert ra.get("released") is True

        # host-b retries after release
        ready_b2 = flags / "ready_b2"
        done_b2 = flags / "done_b2"
        result_b2 = flags / "result_b2.json"
        die_b2 = flags / "die_b2"
        p_b2 = ctx.Process(
            target=_q4_dual_home_worker,
            args=(
                str(home_b),
                "host-b",
                redis_url,
                session_id,
                str(ready_b2),
                str(die_b2),
                str(done_b2),
                str(result_b2),
            ),
            daemon=True,
        )
        p_b2.start()
        deadline = time.time() + 20.0
        while time.time() < deadline and not ready_b2.is_file():
            time.sleep(0.05)
        assert ready_b2.is_file()
        die_b2.write_text("1", encoding="utf-8")
        p_b2.join(timeout=10)
        rb2 = json.loads(result_b2.read_text(encoding="utf-8"))
        assert rb2.get("acquired") is True
        assert rb2.get("lease_host_id") == "host-b"
    finally:
        if p_a.is_alive():
            die_a.write_text("1", encoding="utf-8")
            p_a.join(timeout=5)
            if p_a.is_alive():
                p_a.terminate()
