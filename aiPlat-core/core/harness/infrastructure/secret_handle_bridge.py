"""D-vault-1 bridge — wire SecretsManager into infra.secrets proxy.

Also provides tool-arg scrubbing: reject plaintext API keys when handle mode on.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

_log = logging.getLogger("aiplat.secret_handle")

_PLAIN_KEY_RE = re.compile(
    r"(?:api[_-]?key|access[_-]?token|secret[_-]?key|auth[_-]?token)$",
    re.IGNORECASE,
)


def wire_secret_resolver() -> bool:
    """Register SecretsManager.get as infra secret resolver.

    Returns:
        True if wired.
    """
    try:
        from infra.secrets import register_secret_resolver
        from core.harness.infrastructure.secrets_manager import get_secrets_manager

        sm = get_secrets_manager()
        register_secret_resolver(sm.get)
        _log.debug("infra.secrets resolver wired to SecretsManager")
        return True
    except Exception:
        _log.debug("wire_secret_resolver failed", exc_info=True)
        return False


def secret_handle_enforced() -> bool:
    """Whether plaintext secret values in tool args are rejected.

    Default on; ``AIPLAT_SECRET_HANDLE=off`` disables (ops escape).
    """
    raw = (os.environ.get("AIPLAT_SECRET_HANDLE") or "").strip().lower()
    if raw in {"off", "0", "false", "no", "disabled"}:
        return False
    if raw in {"on", "1", "true", "yes", "enforce"}:
        return True
    return True


def _looks_plaintext_secret(key: str, value: Any) -> bool:
    if not isinstance(value, str):
        return False
    if not _PLAIN_KEY_RE.search(key or ""):
        return False
    v = value.strip()
    if not v or v.lower().startswith("secret_ref:"):
        return False
    # short placeholders / empty-ish
    if len(v) < 8:
        return False
    try:
        from infra.secrets import parse_secret_ref

        if parse_secret_ref(value) is not None:
            return False
    except Exception:
        _log.debug("parse_secret_ref unavailable", exc_info=True)
    return True


def find_plaintext_secret_args(tool_args: Optional[Dict[str, Any]]) -> List[str]:
    """Return tool_arg keys that look like plaintext secrets.

    Args:
        tool_args: tool arguments dict.
    """
    out: List[str] = []
    try:
        from infra.secrets import parse_secret_ref
    except Exception:
        parse_secret_ref = None  # type: ignore[assignment]
        _log.debug("parse_secret_ref unavailable", exc_info=True)

    for k, v in (tool_args or {}).items():
        # Why: dict/string secret_ref forms are handles, not plaintext.
        if parse_secret_ref is not None:
            try:
                if parse_secret_ref(v) is not None:
                    continue
            except Exception:
                _log.debug("parse_secret_ref failed for key=%s", k, exc_info=True)
        if _looks_plaintext_secret(str(k), v):
            out.append(str(k))
        elif isinstance(v, dict):
            for nk, nv in v.items():
                if _looks_plaintext_secret(str(nk), nv):
                    out.append(f"{k}.{nk}")
    return out


def resolve_tool_secret_args(
    tool_args: Optional[Dict[str, Any]],
) -> Tuple[Dict[str, Any], List[str]]:
    """Resolve secret_ref values in-place copy; return (args, resolved_keys).

    Args:
        tool_args: original args.
    """
    from infra.secrets import parse_secret_ref, resolve_secret_ref

    args = dict(tool_args or {})
    resolved: List[str] = []
    for k, v in list(args.items()):
        ref = parse_secret_ref(v)
        if ref is None:
            continue
        plain = resolve_secret_ref(ref)
        if plain is None:
            raise RuntimeError(f"secret_ref unresolved: {ref.name}")
        args[k] = plain
        resolved.append(k)
    return args, resolved


def plan_tool_egress(
    dest: str,
    *,
    via_proxy: bool = True,
    token_ref: Optional[str] = None,
) -> Dict[str, Any]:
    """Plan MCP/Git/HTTP egress via infra proxy (D-vault-3; no network I/O).

    Args:
        dest: target URL or host.
        via_proxy: must be True for sensitive success path.
        token_ref: optional ``secret_ref:NAME`` for Authorization.

    Returns:
        Plan dict from ``infra.secrets.plan_proxied_egress``.
    """
    from infra.secrets import plan_proxied_egress

    return plan_proxied_egress(
        dest,
        via_proxy=via_proxy,
        token_ref=token_ref,
    )
