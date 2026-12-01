"""D-vault-4：egress forwarder-min 真跳夹具。

非目标：不测 CONNECT/TLS；不宣称生产守护进程。
"""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from infra.secrets import (
    classify_egress,
    clear_secret_resolver,
    plan_proxied_egress,
    register_secret_resolver,
)
from infra.secrets.egress_forwarder import (
    execute_proxied_http_get,
    start_egress_forwarder_min,
)


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    clear_secret_resolver()
    monkeypatch.delenv("AIPLAT_EGRESS_PROXY_URL", raising=False)
    monkeypatch.delenv("AIPLAT_EGRESS_PROXY", raising=False)
    yield
    clear_secret_resolver()


def _start_upstream() -> tuple[ThreadingHTTPServer, str]:
    class _H(BaseHTTPRequestHandler):
        def log_message(self, *args):  # noqa: N802
            return

        def do_GET(self):  # noqa: N802
            body = b"upstream-ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _H)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    host, port = httpd.server_address
    return httpd, f"http://{host}:{port}/v1/ping"


def test_forwarder_min_hops_sensitive_via_proxy(monkeypatch):
    """plan → 本地 forwarder → 本地 upstream；access_log 记 hop + Authorization。"""
    upstream, dest = _start_upstream()
    fwd = start_egress_forwarder_min()
    try:
        monkeypatch.setenv("AIPLAT_EGRESS_PROXY_URL", fwd.url)
        # 敏感目的：把 upstream host 标进敏感列表（同机 127.0.0.1）
        monkeypatch.setenv("AIPLAT_SENSITIVE_EGRESS_HOSTS", "127.0.0.1")
        register_secret_resolver(lambda n: {"tok": "LIVE_TOKEN"}.get(n))

        decision = classify_egress(dest, via_proxy=True)
        assert decision.allowed is True
        assert decision.mode == "proxy"

        plan = plan_proxied_egress(
            dest, via_proxy=True, token_ref="secret_ref:tok"
        )
        assert plan["headers"]["Authorization"] == "Bearer LIVE_TOKEN"

        status, body = execute_proxied_http_get(plan)
        assert status == 200
        assert body == b"upstream-ok"
        assert any(
            h.get("host") == "127.0.0.1" and h.get("auth") is True
            for h in fwd.access_log
        )
    finally:
        fwd.stop()
        upstream.shutdown()
        upstream.server_close()


def test_execute_denied_without_proxy_url():
    with pytest.raises(RuntimeError):
        execute_proxied_http_get({"allowed": True, "dest": "http://x/", "proxy_url": ""})
