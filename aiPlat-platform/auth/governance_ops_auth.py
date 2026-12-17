"""Governance ops auth — fail closed without a token.

``POST /governance/jobs`` can start arbitrary shell commands. Agent-bus
register/send and repo-health scan are also mutating. Unsigned access is
only for explicit ``AIPLAT_GOVERNANCE_ALLOW_UNSIGNED``.
"""
from __future__ import annotations

import hmac
import os

from fastapi import HTTPException, Request


def _flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).lower() in ("1", "true", "yes", "y")


def governance_ops_unsigned_allowed() -> bool:
    """True when governance mutating routes may skip the token."""
    return _flag("AIPLAT_GOVERNANCE_ALLOW_UNSIGNED")


def _extract_token(request: Request) -> str:
    return (
        request.headers.get("x-aiplat-governance-ops-token")
        or request.headers.get("X-AiPlat-Governance-Ops-Token")
        or request.headers.get("x-aiplat-api-key")
        or request.headers.get("X-AIPLAT-API-KEY")
        or ""
    ).strip()


def _expected_ops_token() -> str:
    """服务端期望的 ops token（GOVERNANCE_OPS 优先，否则 AIPLAT_API_KEY）。"""
    expected = (os.getenv("AIPLAT_GOVERNANCE_OPS_TOKEN") or "").strip()
    if not expected:
        expected = (os.getenv("AIPLAT_API_KEY") or "").strip()
    return expected


def _static_token_ok(got: str) -> bool:
    expected = _expected_ops_token()
    if not expected or not got or len(expected) != len(got):
        return False
    return hmac.compare_digest(got, expected)


def require_governance_ops_auth(request: Request) -> None:
    """Require a governance-ops token unless unsigned access is explicitly allowed.

    Args:
        request: FastAPI Request。
    """
    if governance_ops_unsigned_allowed():
        return
    if not _flag("AIPLAT_GOVERNANCE_OPS_REQUIRE_AUTH", "true"):
        return

    expected = _expected_ops_token()
    token = _extract_token(request)
    # 为什么：无服务端 token 却收到客户端 API key → 旧逻辑一律 403「invalid」，难排查
    if not expected:
        raise HTTPException(
            status_code=403,
            detail=(
                "governance ops token not configured on server; "
                "set AIPLAT_GOVERNANCE_OPS_TOKEN (or AIPLAT_API_KEY), "
                "or AIPLAT_GOVERNANCE_ALLOW_UNSIGNED=1 for local only"
            ),
        )
    if not token:
        raise HTTPException(
            status_code=401,
            detail=(
                "missing governance ops token "
                "(header X-AiPlat-Governance-Ops-Token or X-AIPLAT-API-KEY)"
            ),
        )

    if _static_token_ok(token):
        return

    raise HTTPException(
        status_code=403,
        detail=(
            "invalid governance ops token "
            "(localStorage active_api_key must match "
            "AIPLAT_GOVERNANCE_OPS_TOKEN or AIPLAT_API_KEY)"
        ),
    )
