"""Egress forwarder-min — 进程内 HTTP 正向代理（D-vault-4）。

非目标：不宣称生产级守护进程 / 高可用；不做 TLS 终止产品化；不替代完整
企业代理。本模块提供可测的最小转发面：plan → 经 ``AIPLAT_EGRESS_PROXY_URL``
发往敏感目的地。

入口：``start_egress_forwarder_min`` / ``execute_proxied_http_get``。
"""

from __future__ import annotations

import logging
import threading
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
_log = logging.getLogger("infra.secrets.egress_forwarder")


class EgressForwarderMin:
    """进程内 HTTP 正向代理句柄。

    Args:
        host: 监听地址。
        port: 监听端口；0 表示系统分配。
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 0):
        """构造未启动的 forwarder-min 句柄。

        Args:
            host: 监听地址。
            port: 监听端口；0 表示系统分配。
        """
        self.host = host
        self.port = int(port)
        self.access_log: List[Dict[str, Any]] = []
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    @property
    def url(self) -> str:
        """代理 base URL（``http://host:port``）。"""
        return f"http://{self.host}:{self.port}"

    def start(self) -> "EgressForwarderMin":
        """启动后台转发线程。

        Returns:
            self（便于链式调用）。
        """
        if self._httpd is not None:
            return self
        owner = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args) -> None:  # noqa: N802
                _log.debug("egress_fwd: " + fmt, *args)

            def do_GET(self) -> None:  # noqa: N802
                self._proxy("GET")

            def do_POST(self) -> None:  # noqa: N802
                self._proxy("POST")

            def do_HEAD(self) -> None:  # noqa: N802
                self._proxy("HEAD")

            def do_CONNECT(self) -> None:  # noqa: N802
                # 为什么：min 面不实现真 CONNECT 隧道，仅记日志并 501
                with owner._lock:
                    owner.access_log.append(
                        {
                            "method": "CONNECT",
                            "path": self.path,
                            "status": 501,
                        }
                    )
                self.send_error(501, "CONNECT not implemented in forwarder-min")

            def _proxy(self, method: str) -> None:
                # Absolute-form: http://host:port/path
                target = self.path
                parsed = urlparse(target)
                if not parsed.scheme or not parsed.hostname:
                    self.send_error(400, "absolute-form URL required")
                    return
                port = parsed.port or (443 if parsed.scheme == "https" else 80)
                if parsed.scheme != "http":
                    self.send_error(501, "forwarder-min only supports http upstream")
                    return
                path = parsed.path or "/"
                if parsed.query:
                    path = f"{path}?{parsed.query}"
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length > 0 else None
                try:
                    conn = HTTPConnection(parsed.hostname, port, timeout=10)
                    headers = {
                        k: v
                        for k, v in self.headers.items()
                        if k.lower() not in ("host", "proxy-connection", "connection")
                    }
                    conn.request(method, path, body=body, headers=headers)
                    resp = conn.getresponse()
                    data = resp.read()
                    status = resp.status
                    with owner._lock:
                        owner.access_log.append(
                            {
                                "method": method,
                                "host": parsed.hostname,
                                "path": path,
                                "status": status,
                                "auth": bool(self.headers.get("Authorization")),
                            }
                        )
                    self.send_response(status)
                    for hk, hv in resp.getheaders():
                        if hk.lower() in ("transfer-encoding", "connection"):
                            continue
                        self.send_header(hk, hv)
                    self.end_headers()
                    if method != "HEAD":
                        self.wfile.write(data)
                    conn.close()
                except Exception as e:
                    _log.warning("forwarder hop failed: %s", e, exc_info=True)
                    with owner._lock:
                        owner.access_log.append(
                            {
                                "method": method,
                                "host": parsed.hostname,
                                "path": path,
                                "status": 502,
                                "error": type(e).__name__,
                            }
                        )
                    self.send_error(502, f"upstream error: {type(e).__name__}")

        httpd = ThreadingHTTPServer((self.host, self.port), _Handler)
        self.port = int(httpd.server_address[1])
        self._httpd = httpd
        t = threading.Thread(target=httpd.serve_forever, name="egress-fwd-min", daemon=True)
        self._thread = t
        t.start()
        _log.info("egress forwarder-min listening on %s", self.url)
        return self

    def stop(self) -> None:
        """停止转发服务。"""
        httpd = self._httpd
        self._httpd = None
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None


def start_egress_forwarder_min(
    host: str = "127.0.0.1", port: int = 0
) -> EgressForwarderMin:
    """启动进程内 egress forwarder-min。

    Args:
        host: 监听地址。
        port: 端口；0=自动。

    Returns:
        已 start 的 ``EgressForwarderMin``。
    """
    return EgressForwarderMin(host=host, port=port).start()


def execute_proxied_http_get(
    plan: Dict[str, Any],
    *,
    timeout: float = 10.0,
) -> Tuple[int, bytes]:
    """按 D-vault plan 经代理发起 HTTP GET（真网络跳）。

    Args:
        plan: ``plan_proxied_egress`` 返回值（需 ``allowed`` + ``proxy_url`` + ``dest``）。
        timeout: 秒。

    Returns:
        ``(status_code, body)``。

    Raises:
        RuntimeError: plan 不允许或缺少 proxy_url。
        ValueError: dest 非 http。
    """
    if not plan or not plan.get("allowed"):
        raise RuntimeError(plan.get("reason") if isinstance(plan, dict) else "egress denied")
    proxy_url = str(plan.get("proxy_url") or "").strip()
    dest = str(plan.get("dest") or "").strip()
    if not proxy_url:
        raise RuntimeError("proxy_url required for execute_proxied_http_get")
    if not dest.startswith("http://"):
        raise ValueError("forwarder-min execute only supports http:// dest")
    headers = dict(plan.get("headers") or {})
    # 为什么：macOS/环境 no_proxy 会旁路 127.0.0.1；用绝对形态直连代理，禁止 bypass
    parsed_proxy = urlparse(proxy_url)
    if not parsed_proxy.hostname:
        raise RuntimeError(f"invalid proxy_url: {proxy_url!r}")
    proxy_port = parsed_proxy.port or 80
    conn = HTTPConnection(parsed_proxy.hostname, proxy_port, timeout=timeout)
    try:
        conn.putrequest("GET", dest)
        for hk, hv in headers.items():
            conn.putheader(str(hk), str(hv))
        conn.putheader("Host", urlparse(dest).netloc)
        conn.endheaders()
        resp = conn.getresponse()
        return int(resp.status), resp.read()
    finally:
        conn.close()
