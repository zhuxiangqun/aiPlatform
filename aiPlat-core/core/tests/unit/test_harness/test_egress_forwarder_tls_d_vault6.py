"""D-vault-6：egress forwarder TLS-min（本机自签名 HTTPS 代理跳）。"""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from infra.secrets import (
    clear_secret_resolver,
    execute_proxied_http_get,
    plan_proxied_egress,
    register_secret_resolver,
    start_egress_forwarder_min,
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
            body = b"tls-upstream-ok"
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
def test_forwarder_tls_min_https_hop(tmp_path, monkeypatch):
    upstream, dest = _start_upstream()
    fwd = start_egress_forwarder_min(
        host="127.0.0.1",
        port=0,
        tls=True,
        cert_dir=str(tmp_path / "certs"),
    )
    try:
        assert fwd.url.startswith("https://127.0.0.1:")
        monkeypatch.setenv("AIPLAT_EGRESS_PROXY_URL", fwd.url)
        monkeypatch.setenv("AIPLAT_SENSITIVE_EGRESS_HOSTS", "127.0.0.1")
        register_secret_resolver(lambda n: {"t": "TOK"}.get(n))
        plan = plan_proxied_egress(dest, via_proxy=True, token_ref="secret_ref:t")
        status, body = execute_proxied_http_get(plan, tls_insecure=True)
        assert status == 200
        assert body == b"tls-upstream-ok"
        assert any(e.get("status") == 200 for e in fwd.access_log)
    finally:
        fwd.stop()
        upstream.shutdown()
        upstream.server_close()
