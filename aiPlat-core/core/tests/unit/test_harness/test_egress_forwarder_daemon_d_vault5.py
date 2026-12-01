"""D-vault-5：egress forwarder daemon-min（独立子进程 + PID 文件）。"""

from __future__ import annotations

import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from infra.secrets import (
    clear_secret_resolver,
    execute_proxied_http_get,
    plan_proxied_egress,
    register_secret_resolver,
    start_egress_forwarder_daemon,
    stop_egress_forwarder_daemon,
)


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    clear_secret_resolver()
    monkeypatch.delenv("AIPLAT_EGRESS_PROXY_URL", raising=False)
    yield
    clear_secret_resolver()


def _start_upstream() -> tuple[ThreadingHTTPServer, str]:
    class _H(BaseHTTPRequestHandler):
        def log_message(self, *args):  # noqa: N802
            return

        def do_GET(self):  # noqa: N802
            body = b"daemon-upstream-ok"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _H)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    host, port = httpd.server_address
    return httpd, f"http://{host}:{port}/ping"


@pytest.mark.integration
def test_forwarder_daemon_min_hop(tmp_path, monkeypatch):
    upstream, dest = _start_upstream()
    pid_path = tmp_path / "fwd.pid"
    url_path = tmp_path / "fwd.url"
    info = start_egress_forwarder_daemon(
        host="127.0.0.1",
        port=0,
        pid_path=str(pid_path),
        url_path=str(url_path),
    )
    try:
        assert info["pid"] > 0
        assert info["url"].startswith("http://127.0.0.1:")
        assert pid_path.is_file()
        monkeypatch.setenv("AIPLAT_EGRESS_PROXY_URL", info["url"])
        monkeypatch.setenv("AIPLAT_SENSITIVE_EGRESS_HOSTS", "127.0.0.1")
        register_secret_resolver(lambda n: {"t": "TOK"}.get(n))
        plan = plan_proxied_egress(dest, via_proxy=True, token_ref="secret_ref:t")
        status, body = execute_proxied_http_get(plan)
        assert status == 200
        assert body == b"daemon-upstream-ok"
        # process still alive
        os.kill(int(info["pid"]), 0)
    finally:
        assert stop_egress_forwarder_daemon(str(pid_path)) is True
        upstream.shutdown()
        upstream.server_close()
        # allow exit
        time.sleep(0.1)
