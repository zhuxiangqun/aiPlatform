"""Egress proxy — sensitive destinations only via configured proxy (D-vault-3).

Success path: tool/MCP/Git declare ``via_proxy`` + optional ``token_ref``;
infra builds Authorization from secret handle. Direct sensitive hosts fail
(reuse D-min-5 host list semantics; CredentialPool ≠ this module).

Non-goals: production HA proxy; SSH; renaming CredentialPool.
Forwarder-min (in-process) lives in ``egress_forwarder`` (D-vault-4).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, Optional, Union
from urllib.parse import urlparse

from infra.secrets.handle import SecretRef, parse_secret_ref, resolve_secret_ref

_TokenRef = Union[SecretRef, str, Dict[str, Any]]


@dataclass(frozen=True)
class EgressDecision:
    """Result of classify_egress.

    Args:
        allowed: whether the call may proceed.
        mode: ``direct`` | ``proxy`` | ``deny``.
        reason: human-readable detail.
        proxy_url: configured proxy when mode=proxy.
    """

    allowed: bool
    mode: str
    reason: str = ""
    proxy_url: str = ""


def get_egress_proxy_url() -> str:
    """Configured egress proxy URL (``AIPLAT_EGRESS_PROXY_URL``).

    Returns:
        Stripped URL or empty if unset.
    """
    return (os.environ.get("AIPLAT_EGRESS_PROXY_URL") or "").strip()


def egress_proxy_required() -> bool:
    """Whether sensitive hosts must use the proxy when one is configured.

    Default: if ``AIPLAT_EGRESS_PROXY_URL`` is set → required.
    Escape: ``AIPLAT_EGRESS_PROXY=off``.
    """
    raw = (os.environ.get("AIPLAT_EGRESS_PROXY") or "").strip().lower()
    if raw in {"off", "0", "false", "no", "disabled"}:
        return False
    return bool(get_egress_proxy_url())


def _host(dest: str) -> str:
    if not dest or not isinstance(dest, str):
        return ""
    dest = dest.strip()
    try:
        parsed = urlparse(dest if "://" in dest else "//" + dest)
        return (parsed.hostname or "").lower()
    except Exception:
        return dest.lower().split("/")[0].split(":")[0]


def _is_sensitive_host(host: str) -> bool:
    """Best-effort sensitive host check without importing core.

    Mirrors D-min-5 defaults; core may pass ``sensitive=True`` explicitly.
    """
    if not host:
        return False
    defaults = (
        "api.openai.com",
        "api.anthropic.com",
        "api.deepseek.com",
        "dashscope.aliyuncs.com",
        "generativelanguage.googleapis.com",
        "api.cohere.ai",
        "api.groq.com",
        "api.mistral.ai",
        "api.together.xyz",
        "api.fireworks.ai",
        "openai.azure.com",
        "github.com",
        "api.github.com",
        "gitlab.com",
    )
    extra = (os.environ.get("AIPLAT_SENSITIVE_EGRESS_HOSTS") or "").strip()
    hosts = list(defaults)
    if extra:
        hosts.extend(h.strip().lower() for h in extra.split(",") if h.strip())
    h = host.lower().strip(".")
    for w in hosts:
        w = w.lower().strip(".")
        if h == w or h.endswith("." + w):
            return True
    return False


def classify_egress(
    dest: str,
    *,
    via_proxy: bool = False,
    sensitive: Optional[bool] = None,
) -> EgressDecision:
    """Classify whether ``dest`` may be reached, and how.

    Args:
        dest: target URL or host.
        via_proxy: caller declares traffic will go through egress proxy.
        sensitive: override sensitivity; None → host list heuristic.

    Returns:
        EgressDecision.
    """
    host = _host(dest)
    is_sens = _is_sensitive_host(host) if sensitive is None else bool(sensitive)
    proxy = get_egress_proxy_url()

    if not is_sens:
        return EgressDecision(
            allowed=True,
            mode="direct",
            reason="non-sensitive destination",
            proxy_url="",
        )

    # Sensitive + explicit via_proxy
    if via_proxy:
        if not proxy:
            return EgressDecision(
                allowed=False,
                mode="deny",
                reason="REJECT: via_proxy set but AIPLAT_EGRESS_PROXY_URL unset (D-vault-3)",
                proxy_url="",
            )
        return EgressDecision(
            allowed=True,
            mode="proxy",
            reason=f"sensitive host '{host}' via egress proxy",
            proxy_url=proxy,
        )

    # Why: D-min-5 deny-direct; D-vault-3 success path is only via_proxy.
    return EgressDecision(
        allowed=False,
        mode="deny",
        reason=(
            f"REJECT: sensitive egress to '{host}' must use via_proxy "
            f"(D-vault-3); set AIPLAT_EGRESS_PROXY_URL"
        ),
        proxy_url=proxy,
    )


def build_proxied_auth_headers(
    *,
    token_ref: Optional[_TokenRef] = None,
    header_name: str = "Authorization",
    scheme: str = "Bearer",
) -> Dict[str, str]:
    """Build auth headers from a secret_ref (plaintext stays in infra).

    Args:
        token_ref: secret handle; None → empty headers.
        header_name: HTTP header name.
        scheme: auth scheme prefix (Bearer / token).

    Returns:
        Headers dict (may be empty).

    Raises:
        RuntimeError: token_ref set but unresolved.
    """
    if token_ref is None or (isinstance(token_ref, str) and not token_ref.strip()):
        return {}
    token = resolve_secret_ref(token_ref)
    if not token:
        ref = parse_secret_ref(token_ref)
        name = ref.name if ref else str(token_ref)
        raise RuntimeError(f"egress token secret_ref unresolved: {name}")
    value = f"{scheme} {token}".strip() if scheme else token
    return {header_name: value}


def plan_proxied_egress(
    dest: str,
    *,
    via_proxy: bool = True,
    token_ref: Optional[_TokenRef] = None,
    sensitive: Optional[bool] = None,
) -> Dict[str, Any]:
    """Plan a proxied MCP/Git/HTTP egress call (no network I/O).

    Args:
        dest: target URL/host.
        via_proxy: must be True for sensitive success path.
        token_ref: optional auth handle.
        sensitive: optional sensitivity override.

    Returns:
        Plan dict: allowed, mode, proxy_url, headers (auth only), dest, reason.

    Raises:
        RuntimeError: denied or token unresolved.
    """
    decision = classify_egress(dest, via_proxy=via_proxy, sensitive=sensitive)
    if not decision.allowed:
        raise RuntimeError(decision.reason)
    headers = build_proxied_auth_headers(token_ref=token_ref) if token_ref else {}
    return {
        "allowed": True,
        "mode": decision.mode,
        "proxy_url": decision.proxy_url,
        "dest": dest,
        "headers": headers,
        "reason": decision.reason,
    }
