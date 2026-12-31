"""
Backwards-compatible exports for RBAC helpers.

New code should import from:
- core.api.deps.actor import actor_from_http
- core.api.deps.guard import rbac_guard / rbac_decide
"""

from __future__ import annotations

from .actor import actor_from_http, header_identity_allowed
from .guard import rbac_decide, rbac_guard

__all__ = ["actor_from_http", "header_identity_allowed", "rbac_decide", "rbac_guard"]
