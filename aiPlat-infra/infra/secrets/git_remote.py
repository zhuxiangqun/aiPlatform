"""Git remote injection — infra embeds tokens; agents see redacted URLs (D-vault-2).

Non-goals: full egress proxy (D-vault-3); SSH agent sockets; CredentialPool.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple, Union
from urllib.parse import quote, urlparse, urlunparse

from infra.secrets.handle import SecretRef, parse_secret_ref, resolve_secret_ref

_TokenRef = Union[SecretRef, str, Dict[str, Any]]


def is_token_bearing_url(url: str) -> bool:
    """Whether a git remote URL embeds userinfo (likely a token).

    Args:
        url: remote URL string.
    """
    if not url or not isinstance(url, str):
        return False
    s = url.strip()
    if "://" not in s:
        return False
    try:
        parsed = urlparse(s)
    except Exception:
        return False
    return bool(parsed.username or parsed.password)


def redact_git_remote_url(url: str) -> str:
    """Strip userinfo from an https/http remote for agent/config/logs.

    Args:
        url: possibly authenticated remote URL.

    Returns:
        URL without username/password; non-URL strings returned unchanged.
    """
    if not url or not isinstance(url, str):
        return url or ""
    s = url.strip()
    if "://" not in s:
        return s
    try:
        parsed = urlparse(s)
    except Exception:
        return s
    if not (parsed.username or parsed.password):
        return s
    # Rebuild netloc without userinfo
    host = parsed.hostname or ""
    if parsed.port:
        host = f"{host}:{parsed.port}"
    return urlunparse(
        (parsed.scheme, host, parsed.path, parsed.params, parsed.query, parsed.fragment)
    )


def inject_git_remote_url(
    base_url: str,
    *,
    token_ref: _TokenRef,
    username: str = "x-access-token",
) -> str:
    """Build authenticated https remote by resolving ``token_ref`` (infra-side).

    SSH / scp-like URLs are returned unchanged (token embedding N/A).
    If ``base_url`` itself is a secret_ref form, resolve it first then inject.

    Args:
        base_url: clean repo URL or ``secret_ref:NAME`` for the URL.
        token_ref: secret handle for the access token.
        username: https username (GitHub PAT convention: x-access-token).

    Returns:
        Operational URL for ``git clone`` / ``remote set-url`` only.

    Raises:
        RuntimeError: resolver missing or token unresolved.
        ValueError: empty base / unsupported scheme for injection.
    """
    url = (base_url or "").strip()
    if not url:
        raise ValueError("base_url required")

    # Why: callers may store the whole URL as a vault secret.
    url_as_ref = parse_secret_ref(url)
    if url_as_ref is not None:
        resolved_url = resolve_secret_ref(url_as_ref)
        if not resolved_url:
            raise RuntimeError(f"repo url secret_ref unresolved: {url_as_ref.name}")
        url = resolved_url.strip()

    if url.startswith("git@") or url.startswith("ssh://"):
        return url

    token = resolve_secret_ref(token_ref)
    if not token:
        ref = parse_secret_ref(token_ref)
        name = ref.name if ref else str(token_ref)
        raise RuntimeError(f"git token secret_ref unresolved: {name}")

    # Avoid double-embedding
    url = redact_git_remote_url(url)
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"cannot inject token into scheme={parsed.scheme!r}")
    user = quote(username or "x-access-token", safe="")
    pw = quote(token, safe="")
    host = parsed.hostname or ""
    if parsed.port:
        host = f"{host}:{parsed.port}"
    netloc = f"{user}:{pw}@{host}"
    return urlunparse(
        (parsed.scheme, netloc, parsed.path, parsed.params, parsed.query, parsed.fragment)
    )


def prepare_git_remote(
    repo_url: str,
    *,
    token_ref: Optional[_TokenRef] = None,
) -> Tuple[str, str]:
    """Resolve operational + public remotes for clone/pull.

    Args:
        repo_url: configured repo URL (may be secret_ref or already redacted).
        token_ref: optional token handle; when set, inject into https URL.

    Returns:
        ``(operational_url, public_url)`` — public never carries userinfo.
    """
    raw = (repo_url or "").strip()
    if not raw:
        return "", ""

    # Resolve URL-as-secret without token
    url_ref = parse_secret_ref(raw)
    if url_ref is not None and token_ref is None:
        resolved = resolve_secret_ref(url_ref)
        if not resolved:
            raise RuntimeError(f"repo url secret_ref unresolved: {url_ref.name}")
        op = resolved.strip()
        return op, redact_git_remote_url(op)

    if token_ref is not None and str(token_ref).strip():
        op = inject_git_remote_url(raw, token_ref=token_ref)
        return op, redact_git_remote_url(op)

    # Plain URL — still redact if someone stuffed a token in
    return raw, redact_git_remote_url(raw)


def credential_file_basenames() -> Tuple[str, ...]:
    """Basenames agents must not read for git tokens (D-vault-2)."""
    return (
        ".netrc",
        ".git-credentials",
        "git-credentials",
        "credentials",
        "credentials.json",
    )
