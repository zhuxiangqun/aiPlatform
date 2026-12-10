"""Q1 redis-cluster-min：本机 3 节点 Redis Cluster 真租约。

非目标：不宣称跨机生产 Cluster / 副本 HA；无 redis-server 时 skip。
"""

from __future__ import annotations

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


def _redis_bins() -> tuple[str, str]:
    return shutil.which("redis-server") or "", shutil.which("redis-cli") or ""


pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def local_redis_cluster(tmp_path_factory):
    """起 3 主零副本 ephemeral Cluster；失败则 skip。"""
    server_bin, cli_bin = _redis_bins()
    if not server_bin or not cli_bin:
        pytest.skip("redis-server/redis-cli not installed")
    base = tmp_path_factory.mktemp("q1_redis_cluster")
    nodes: list[tuple[int, int, Path]] = []
    procs: list[subprocess.Popen] = []
    try:
        for i in range(3):
            port = _free_port()
            bus = _free_port()
            d = base / f"n{i}"
            d.mkdir()
            conf = d / "redis.conf"
            conf.write_text(
                "\n".join(
                    [
                        f"port {port}",
                        "bind 127.0.0.1",
                        "cluster-enabled yes",
                        "cluster-config-file nodes.conf",
                        "cluster-node-timeout 5000",
                        f"cluster-port {bus}",
                        "appendonly no",
                        'save ""',
                        f"dir {d}",
                        "protected-mode no",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            logf = open(d / "server.log", "w", encoding="utf-8")
            proc = subprocess.Popen(
                [server_bin, str(conf)],
                stdout=logf,
                stderr=subprocess.STDOUT,
            )
            procs.append(proc)
            nodes.append((port, bus, d))

        deadline = time.time() + 15.0
        while time.time() < deadline:
            ok = 0
            for port, _, _ in nodes:
                r = subprocess.run(
                    [cli_bin, "-h", "127.0.0.1", "-p", str(port), "ping"],
                    capture_output=True,
                    text=True,
                )
                if r.stdout.strip() == "PONG":
                    ok += 1
            if ok == 3:
                break
            time.sleep(0.05)
        else:
            pytest.skip("ephemeral cluster nodes failed to become ready")

        create = (
            [cli_bin, "--cluster", "create"]
            + [f"127.0.0.1:{p}" for p, _, _ in nodes]
            + ["--cluster-replicas", "0", "--cluster-yes"]
        )
        r = subprocess.run(create, capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            pytest.skip(f"redis-cli --cluster create failed: {r.stderr or r.stdout}")

        # wait cluster ok
        seed = nodes[0][0]
        deadline = time.time() + 15.0
        while time.time() < deadline:
            info = subprocess.run(
                [cli_bin, "-h", "127.0.0.1", "-p", str(seed), "cluster", "info"],
                capture_output=True,
                text=True,
            )
            if "cluster_state:ok" in (info.stdout or ""):
                break
            time.sleep(0.05)
        else:
            pytest.skip("cluster_state not ok")

        yield {
            "url": f"redis://127.0.0.1:{seed}/0",
            "ports": [p for p, _, _ in nodes],
            "seed_port": seed,
        }
    finally:
        for proc in procs:
            try:
                proc.send_signal(signal.SIGTERM)
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


@pytest.fixture()
def cluster_lease(local_redis_cluster, monkeypatch):
    from core.harness.execution import session_lease as sl

    monkeypatch.setenv("AIPLAT_SESSION_LEASE_BACKEND", "redis")
    monkeypatch.setenv("AIPLAT_SESSION_LEASE_REDIS_URL", local_redis_cluster["url"])
    monkeypatch.setenv("AIPLAT_SESSION_LEASE_REDIS_CLUSTER", "1")
    monkeypatch.setenv("AIPLAT_HOST_ID", "dev-local-cluster")
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)
    monkeypatch.delenv("AIPLAT_SESSION_LEASE_ALLOW_FILE", raising=False)
    monkeypatch.setattr(sl, "_redis_override", None)
    monkeypatch.setattr(sl, "_redis_client", None)
    yield local_redis_cluster
    monkeypatch.setattr(sl, "_redis_client", None)
    monkeypatch.setattr(sl, "_redis_override", None)


@pytest.mark.integration
def test_q1_redis_cluster_min_acquire_conflict_release(cluster_lease):
    from core.harness.execution.session_lease import (
        SessionWriterConflict,
        acquire_session_writer,
        release_session_writer,
        session_writer_holder,
    )

    a = acquire_session_writer("sess_cluster_min", worker_id="cw1", ttl_s=30)
    assert a["backend"] == "redis"
    assert a.get("host_id") == "dev-local-cluster"
    with pytest.raises(SessionWriterConflict):
        acquire_session_writer("sess_cluster_min", worker_id="cw2", ttl_s=30)
    assert release_session_writer("sess_cluster_min", worker_id="cw1") is True
    assert session_writer_holder("sess_cluster_min") is None
    b = acquire_session_writer("sess_cluster_min", worker_id="cw2", ttl_s=30)
    assert b["worker_id"] == "cw2"
    release_session_writer("sess_cluster_min", worker_id="cw2")
