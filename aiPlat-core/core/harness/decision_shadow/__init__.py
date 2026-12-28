"""Ollaya / typed-decision shadow（默认静音；可配 endpoint 后异步 HTTP）。

Honesty:
  - Default ``enabled=false``; no DomainRouter.classify hook.
  - Endpoint 空时不发网；启用后 POST ``/api/decide``，失败可丢。
  - ≠ soft-audit 主路径替换；≠ token savings；≠ Phase 1b T3 replace.
"""

from core.harness.decision_shadow.audit import AUDIT_FIELD_WHITELIST, redact_payload
from core.harness.decision_shadow.client import (
    DecisionClient,
    build_decide_request,
    parse_decide_response,
)
from core.harness.decision_shadow.config import (
    DecisionShadowConfig,
    load_decision_shadow_config,
)
from core.harness.decision_shadow.dispatcher import (
    ShadowDispatcher,
    get_shadow_dispatcher,
    reset_shadow_dispatcher_for_tests,
)
from core.harness.decision_shadow.independent_decide import independent_decide

__all__ = [
    "AUDIT_FIELD_WHITELIST",
    "DecisionClient",
    "DecisionShadowConfig",
    "ShadowDispatcher",
    "build_decide_request",
    "get_shadow_dispatcher",
    "independent_decide",
    "load_decision_shadow_config",
    "parse_decide_response",
    "redact_payload",
    "reset_shadow_dispatcher_for_tests",
]
