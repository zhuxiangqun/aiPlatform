"""Egress forwarder-min — 进程内/子进程 HTTP(S) 正向代理（D-vault-4/5/6）。

非目标：不宣称生产 HA / 企业 CA 产品化；不替代完整企业代理。
入口：``start_egress_forwarder_min`` / ``start_egress_forwarder_daemon`` /
``ensure_self_signed_pair`` / ``execute_proxied_http_get``。
"""

from __future__ import annotations

import logging
import os
import signal
import ssl
import subprocess
import sys
import threading
import time
from http.client import HTTPConnection, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

_log = logging.getLogger("infra.secrets.egress_forwarder")


def ensure_self_signed_pair(
    cert_dir: str,
    *,
    common_name: str = "127.0.0.1",
) -> Tuple[str, str]:
    """生成（或复用）本机自签名证书对（TLS-min）。

    Args:
        cert_dir: 写入目录。
        common_name: 证书 CN。

    Returns:
        ``(cert_path, key_path)``。

    Raises:
        RuntimeError: openssl 不可用或生成失败。
    """
    d = Path(cert_dir)
    d.mkdir(parents=True, exist_ok=True)
    cert = d / "forwarder.crt"
    key = d / "forwarder.key"
    if cert.is_file() and key.is_file():
        return str(cert), str(key)
    openssl = "openssl"
    cmd = [
        openssl,
        "req",
        "-x509",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-keyout",
        str(key),
        "-out",
        str(cert),
        "-days",
        "1",
        "-subj",
        f"/CN={common_name}",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not cert.is_file() or not key.is_file():
        raise RuntimeError(f"openssl self-signed failed: {r.stderr or r.stdout}")
    return str(cert), str(key)


class EgressForwarderMin:
    """进程内 HTTP(S) 正向代理句柄。

    Args:
        host: 监听地址。
        port: 监听端口；0 表示系统分配。
        tls: 是否启用 TLS 终止（自签名/给定证书）。
        certfile: TLS 证书路径（tls=True 时必填）。
        keyfile: TLS 私钥路径（tls=True 时必填）。
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 0,
        *,
        tls: bool = False,
        certfile: str = "",
        keyfile: str = "",
    ):
        """构造未启动的 forwarder-min 句柄。

        Args:
            host: 监听地址。
            port: 监听端口；0 表示系统分配。
            tls: 启用 HTTPS 监听。
            certfile: 证书路径。
            keyfile: 私钥路径。
        """
        self.host = host
        self.port = int(port)
        self.tls = bool(tls)
        self.certfile = str(certfile or "")
        self.keyfile = str(keyfile or "")
        self.access_log: List[Dict[str, Any]] = []
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    @property
    def url(self) -> str:
        """代理 base URL（``http(s)://host:port``）。"""
        scheme = "https" if self.tls else "http"
        return f"{scheme}://{self.host}:{self.port}"

    def start(self) -> "EgressForwarderMin":
        """启动后台转发线程。

        Returns:
            self（便于链式调用）。

        Raises:
            ValueError: tls=True 但缺证书。
        """
        if self._httpd is not None:
            return self
        if self.tls and (not self.certfile or not self.keyfile):
            raise ValueError("tls=True requires certfile and keyfile")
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
        if self.tls:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(certfile=self.certfile, keyfile=self.keyfile)
            httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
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
    host: str = "127.0.0.1",
    port: int = 0,
    *,
    tls: bool = False,
    certfile: str = "",
    keyfile: str = "",
    cert_dir: str = "",
) -> EgressForwarderMin:
    """启动进程内 egress forwarder-min。

    Args:
        host: 监听地址。
        port: 端口；0=自动。
        tls: 启用 HTTPS 监听（TLS-min）。
        certfile: 证书路径；与 keyfile 成对。
        keyfile: 私钥路径。
        cert_dir: 若 tls 且未给证书，于此目录生成自签名对。

    Returns:
        已 start 的 ``EgressForwarderMin``。
    """
    cf, kf = certfile, keyfile
    if tls and (not cf or not kf):
        if not cert_dir:
            raise ValueError("tls requires certfile/keyfile or cert_dir")
        cf, kf = ensure_self_signed_pair(cert_dir)
    return EgressForwarderMin(
        host=host, port=port, tls=tls, certfile=cf, keyfile=kf
    ).start()


def execute_proxied_http_get(
    plan: Dict[str, Any],
    *,
    timeout: float = 10.0,
    tls_insecure: bool = True,
) -> Tuple[int, bytes]:
    """按 D-vault plan 经代理发起 HTTP GET（真网络跳）。

    Args:
        plan: ``plan_proxied_egress`` 返回值（需 ``allowed`` + ``proxy_url`` + ``dest``）。
        timeout: 秒。
        tls_insecure: HTTPS 代理时不校验证书（本机自签名 TLS-min）。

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
    scheme = (parsed_proxy.scheme or "http").lower()
    proxy_port = parsed_proxy.port or (443 if scheme == "https" else 80)
    if scheme == "https":
        ctx = ssl._create_unverified_context() if tls_insecure else None
        conn: HTTPConnection = HTTPSConnection(
            parsed_proxy.hostname, proxy_port, timeout=timeout, context=ctx
        )
    else:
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


def start_egress_forwarder_daemon(
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    pid_path: str = "",
    url_path: str = "",
    tls: bool = False,
    certfile: str = "",
    keyfile: str = "",
    cert_dir: str = "",
) -> Dict[str, Any]:
    """以独立子进程启动 forwarder-min（daemon-min，非 HA）。

    Args:
        host: 监听地址。
        port: 端口；0=子进程自选并回写 url_path。
        pid_path: PID 文件路径（必填）。
        url_path: 写入 ``http(s)://host:port`` 的路径（必填）。
        tls: 启用 HTTPS 监听。
        certfile: 证书路径。
        keyfile: 私钥路径。
        cert_dir: 自签名生成目录（tls 且无证书时）。

    Returns:
        ``{pid, url, pid_path, url_path}``。

    Raises:
        ValueError: 缺 pid/url 路径。
        RuntimeError: 子进程未在时限内写出 url。
    """
    if not pid_path or not url_path:
        raise ValueError("pid_path and url_path are required")
    pid_file = Path(pid_path)
    url_file = Path(url_path)
    pid_file.parent.mkdir(parents=True, exist_ok=True)
    url_file.parent.mkdir(parents=True, exist_ok=True)
    if url_file.exists():
        url_file.unlink()
    cf, kf = certfile, keyfile
    if tls and (not cf or not kf):
        if not cert_dir:
            raise ValueError("daemon tls requires certfile/keyfile or cert_dir")
        cf, kf = ensure_self_signed_pair(cert_dir)
    cmd = [
        sys.executable,
        "-m",
        "infra.secrets.egress_forwarder",
        "--host",
        host,
        "--port",
        str(int(port)),
        "--pid-file",
        str(pid_file),
        "--url-file",
        str(url_file),
    ]
    if tls:
        cmd.extend(["--tls", "--cert-file", cf, "--key-file", kf])
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    deadline = time.time() + 10.0
    url = ""
    while time.time() < deadline:
        if url_file.is_file():
            url = url_file.read_text(encoding="utf-8").strip()
            if url:
                break
        if proc.poll() is not None:
            raise RuntimeError(f"forwarder daemon exited early code={proc.returncode}")
        time.sleep(0.05)
    if not url:
        try:
            os.kill(proc.pid, signal.SIGTERM)
        except OSError:
            # 为什么：进程可能已退出；仍要向上抛出启动失败
            _log.debug("SIGTERM after daemon url timeout failed", exc_info=True)
        raise RuntimeError("forwarder daemon did not write url file")
    pid_file.write_text(str(proc.pid), encoding="utf-8")
    return {"pid": int(proc.pid), "url": url, "pid_path": str(pid_file), "url_path": str(url_file)}


def stop_egress_forwarder_daemon(pid_path: str) -> bool:
    """按 PID 文件停止 daemon-min。

    Args:
        pid_path: ``start_egress_forwarder_daemon`` 写入的 PID 文件。

    Returns:
        True 若已发送终止或进程不存在。
    """
    path = Path(pid_path)
    if not path.is_file():
        return False
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
    except Exception:
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        # 为什么：进程可能已不存在，视为已停止
        _log.debug("SIGTERM daemon pid=%s not running", pid, exc_info=True)
    deadline = time.time() + 5.0
    while time.time() < deadline:
        try:
            os.kill(pid, 0)
            time.sleep(0.05)
        except OSError:
            break
    try:
        path.unlink(missing_ok=True)
    except Exception:
        _log.debug("unlink pid file failed", exc_info=True)
    return True


def _daemon_main(argv: Optional[List[str]] = None) -> int:
    """CLI 入口：常驻运行 forwarder 并写 pid/url 文件。"""
    import argparse

    p = argparse.ArgumentParser(prog="egress_forwarder")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--pid-file", required=True)
    p.add_argument("--url-file", required=True)
    p.add_argument("--tls", action="store_true")
    p.add_argument("--cert-file", default="")
    p.add_argument("--key-file", default="")
    args = p.parse_args(argv)
    fwd = start_egress_forwarder_min(
        host=args.host,
        port=args.port,
        tls=bool(args.tls),
        certfile=args.cert_file,
        keyfile=args.key_file,
    )
    Path(args.url_file).write_text(fwd.url, encoding="utf-8")
    Path(args.pid_file).write_text(str(os.getpid()), encoding="utf-8")

    def _stop(*_a):
        fwd.stop()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    raise SystemExit(_daemon_main())
