"""

PolicyGate (Phase 3 - minimal).



Enforces:

- Permission checks (RBAC) via PermissionManager

- Best-effort approval checks via ApprovalManager (when present)



Design goal:

All tool syscalls must pass through PolicyGate in future phases.

In Phase 3 we make it opt-in for approval to avoid double-approval while

existing loops still do their own approval checks.

"""



from __future__ import annotations



from dataclasses import dataclass

from enum import Enum

from typing import Any, Dict, List, Optional, Tuple

import os

import hashlib

import fnmatch

import logging

import os



logger = logging.getLogger(__name__)



from core.apps.tools.permission import Permission  # noqa: allowed — data type (enum)

from core.harness.kernel.runtime import get_kernel_runtime

from core.policy.engine import evaluate_tool_policy_snapshot, PolicyDecision as EngineDecision
from core.services.tenant_store_protocol import get_tenant_store  # P0-A3: tenant policy via injected store
from core.harness.knowledge.domain_router import DomainRouter

# DI: resolve_skill_permission via SkillPermissionResolver





class PolicyDecision(str, Enum):

    """PolicyDecision。"""
    ALLOW = "allow"

    DENY = "deny"

    APPROVAL_REQUIRED = "approval_required"





class PolicyScope(str, Enum):

    """Scope of a policy rule — from broad to narrow."""

    GLOBAL = "global"

    INDUSTRY = "industry"

    CUSTOMER = "customer"

    SESSION = "session"





@dataclass

class PolicyResult:

    """PolicyResult。"""
    decision: PolicyDecision

    reason: Optional[str] = None

    approval_request_id: Optional[str] = None

    tenant_id: Optional[str] = None

    scope: PolicyScope = PolicyScope.GLOBAL

    policy_version: Optional[int] = None

    # OpenWorker-inspired governance metadata (audit / UI)
    risk_class: Optional[str] = None

    approval_source: Optional[str] = None

    approval_rule_id: Optional[str] = None

    hard_floor: bool = False

    # Unattended Inbox park id (OpenWorker P1)
    inbox_item_id: Optional[str] = None

    attendance: Optional[str] = None





# ── Architecture boundary enforcement (§5.1, §5.29, §5.30) ──────



# Layer definition: which directories belong to which layer

_ARCH_LAYERS = {

    "core": ["aiPlat-core/core/", "aiPlat-core/"],

    "platform": ["aiPlat-platform/"],

    "infra": ["aiPlat-infra/"],

    "app": ["aiPlat-app/"],

}



# Which layers are PROTECTED — writes from other layers are denied

_LAYER_PROTECTION = {

    "core": ["platform", "app"],       # platform/app must not write to core/

    "infra": ["core", "platform", "app"],  # no layer writes to infra except infra

    "platform": [],                      # platform can be written by platform (own layer)

}





def _check_arch_boundary(filepath: str, tool_name: str) -> Optional[str]:

    u"""Check if a file write crosses protected layer boundaries.



    Returns: violation reason string if denied, None if allowed.

    """

    path = str(filepath)

    # Determine which layer the file belongs to

    target_layer = None

    for layer, prefixes in _ARCH_LAYERS.items():

        for prefix in prefixes:

            if prefix in path:

                target_layer = layer

                break

        if target_layer:

            break



    if not target_layer:

        return None  # outside project scope — allow



    # infra is fully protected — no external writes

    if target_layer == "infra":

        return f"architecture_violation: writing to infra/ layer is protected. Use infra-specific APIs."



    # core is protected from platform/app

    if target_layer == "core":

        return f"architecture_violation: writing to core/ from non-core layer is forbidden. Use CoreFacade."



    return None  # allowed





@__import__("functools").lru_cache(maxsize=1)

def _get_protected_paths() -> set:

    """Load protected paths (cached in memory, refreshed on restart)."""

    protected = {"/**/auth/**", "/**/crypto/**", "/**/migration/**",

                 "/**/billing/**", "/**/payment/**", "/**/security/**",

                 "/**/secrets/**", "/**/.env*", "/**/credentials/**"}

    try:

        import yaml

        rules_file = __import__("pathlib").Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent

        rules_file = rules_file / "aiPlat-core" / "core" / "management" / "arch_guard_rules.yaml"

        if rules_file.exists():

            with open(rules_file) as f:

                data = yaml.safe_load(f)

            for rule in data.get("rules", []):

                af = rule.get("auto_fix", {})

                if af.get("enabled") and af.get("safety_level") == "high":

                    for p in rule.get("check", {}).get("paths", []):

                        protected.add(p)

    except Exception as e:

        logging.debug(str(e), exc_info=True)

    return protected





def _check_protected_paths(filepath: str) -> str:

    """Check if filepath matches any protected path pattern. Returns reason or ''."""

    import fnmatch

    path = str(filepath)

    for pattern in _get_protected_paths():

        if fnmatch.fnmatch(path, pattern) or pattern.strip("*") in path:

            return f"'{path}' matches protected pattern '{pattern}'"

    return ""






def _parse_policy_fail_mode(raw: Optional[str], *, default: str = "open") -> str:
    """Normalize AIPLAT_POLICY_FAIL_* values to open|ask|closed."""
    v = (raw or default or "open").strip().lower()
    if v in ("closed", "deny", "fail-closed", "fail_closed"):
        return "closed"
    if v in ("ask", "approval", "fail-ask", "fail_ask"):
        return "ask"
    if v in ("open", "allow", "fail-open", "fail_open"):
        return "open"
    return "open"


def resolve_runtime_profile() -> str:
    """Normalize deploy profile for fail-mode grayscale (P0-2).

    Reads ``AIPLAT_PROFILE`` then ``AIPLAT_ENV``. Empty → ``""`` (compat / unset).
    """
    raw = (os.getenv("AIPLAT_PROFILE") or os.getenv("AIPLAT_ENV") or "").strip().lower()
    if raw in ("production", "prod"):
        return "production"
    if raw in ("staging", "stage", "preprod"):
        return "staging"
    if raw in ("development", "dev", "local", "test"):
        return "development"
    return raw


def default_fail_mode_for_profile(profile: Optional[str] = None) -> str:
    """Profile-based default when ``AIPLAT_POLICY_FAIL_MODE`` is unset (P0-2 grayscale).

    Args:
        profile: 评测 profile。
    """
    p = resolve_runtime_profile() if profile is None else str(profile or "").strip().lower()
    if p in ("production", "prod", "staging", "stage", "preprod"):
        return "closed"
    if p in ("development", "dev", "local", "test"):
        return "ask"
    return "open"


def _iso_deadline_passed(raw: Optional[str]) -> Optional[bool]:
    """Return True if deadline passed, False if still active, None if unset/invalid."""
    s = (raw or "").strip()
    if not s:
        return None
    try:
        from datetime import datetime, timezone

        text = s.replace("Z", "+00:00")
        deadline = datetime.fromisoformat(text)
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) >= deadline
    except ValueError:
        return None


def fail_open_override_honored() -> bool:
    """Whether an explicit fail-open in prod/staging is still inside its whitelist window.

    ``AIPLAT_POLICY_FAIL_OPEN_UNTIL`` (ISO-8601) required for production/staging open
    overrides; expired or missing → override not honored (fall back to profile default).
    Development / unset profile: explicit open always honored (dev escape).
    """
    profile = resolve_runtime_profile()
    if profile not in ("production", "staging"):
        return True
    passed = _iso_deadline_passed(os.getenv("AIPLAT_POLICY_FAIL_OPEN_UNTIL"))
    if passed is True:
        return False  # expired → auto restore
    if passed is False:
        return True  # still in window
    # missing/invalid until on prod/staging → do not honor open (force profile default)
    return False


def resolve_policy_fail_mode(*, critical: bool = False) -> str:
    """Resolve policy infra degradation mode (安全体系审计 §4.1 方案 C + P0-2 grayscale).

    Args:
        critical: critical 参数。
    """
    explicit = os.getenv("AIPLAT_POLICY_FAIL_MODE")
    if explicit is not None and str(explicit).strip() != "":
        base = _parse_policy_fail_mode(explicit, default="open")
        if base == "open" and not fail_open_override_honored():
            base = default_fail_mode_for_profile()
    else:
        base = default_fail_mode_for_profile()
    if not critical:
        return "open"
    crit_raw = os.getenv("AIPLAT_POLICY_FAIL_CRITICAL_MODE")
    if crit_raw is not None and str(crit_raw).strip() != "":
        return _parse_policy_fail_mode(crit_raw, default=base)
    return base


def audit_policy_fail_mode_config() -> Dict[str, Any]:
    """Config drift snapshot for health / IR (P0-2). Not a permission decision."""
    profile = resolve_runtime_profile()
    explicit = os.getenv("AIPLAT_POLICY_FAIL_MODE")
    effective_critical = resolve_policy_fail_mode(critical=True)
    expected = default_fail_mode_for_profile(profile or None)
    open_until = (os.getenv("AIPLAT_POLICY_FAIL_OPEN_UNTIL") or "").strip()
    open_honored = fail_open_override_honored()
    explicit_norm = _parse_policy_fail_mode(explicit, default="") if (explicit or "").strip() else ""
    explicit_open = explicit_norm == "open"
    # Drift: effective open in prodish, OR attempted open without valid UNTIL window
    drift = bool(
        profile in ("production", "staging")
        and (effective_critical == "open" or (explicit_open and not open_honored))
    )
    return {
        "profile": profile or "(unset)",
        "explicit_fail_mode": (explicit or "").strip() or "(unset)",
        "expected_default": expected,
        "effective_critical": effective_critical,
        "fail_open_until": open_until or "(unset)",
        "fail_open_override_honored": open_honored,
        "drift_fail_open_in_prodish": drift,
        "ok": not drift,
    }


class PolicyGate:

    """PolicyGate。"""
    def __init__(self) -> None:

        # Dev escape hatch: disable approvals entirely.

        """初始化。
        """
        self._disable_approvals = os.getenv("AIPLAT_APPROVALS_DISABLED", "false").lower() in (

            "1", "true", "yes", "y",

        )

        self._enforce_approval = os.getenv("AIPLAT_SYSCALL_ENFORCE_APPROVAL", "false").lower() in (  # noqa: known-design

            "1", "true",

        )

        # Phase 22 G3: Admin deny override whitelist

        self._deny_override_users = set(

            u.strip() for u in os.getenv("AIPLAT_DENY_OVERRIDE_USERS", "").split(",") if u.strip()

        )

        # v3.0: adaptive security — dynamic risk scoring per user/operation

        self._adaptive_mode = os.getenv("AIPLAT_ADAPTIVE_SECURITY", "false").lower() in ("1", "true")

        # Seed / tighten RiskClass catalog (OpenWorker-inspired; no-op if already present).
        try:
            from core.harness.infrastructure.gates.risk_class import (
                RiskClass,
                register_risk,
            )
            register_risk("shell_exec", RiskClass.EXEC)
            register_risk("code_execution", RiskClass.EXEC)
            register_risk("file_operations", RiskClass.WRITE_LOCAL)
        except Exception as e:
            logging.debug("risk_class seed skipped: %s", e, exc_info=True)

    def _compute_risk_score(self, user_id: str, operation: str) -> float:

        """Dynamic risk score 0.0-1.0 from user's recent policy decisions.

        Used by adaptive security to auto-escalate high-risk tool calls.

        """

        try:

            from core.services.execution_store import get_execution_store

            store = get_execution_store()

            recent = store.get_recent_policy_decisions(user_id, limit=10)

            if not recent:

                return 0.0

            denials = sum(1 for d in recent if d.get("decision") == "DENY")

            base_risk = denials / len(recent)

            op_weight = _OPERATION_RISK_WEIGHTS.get(operation, 0.0)

            return min(1.0, base_risk + op_weight)

        except Exception:

            return 0.0



    # Operations with elevated baseline risk (write > execute > read)

    _OPERATION_RISK_WEIGHTS: ClassVar[Dict[str, float]] = {

        "tool:sys_file_write": 0.3,

        "tool:sys_file_edit": 0.3,

        "tool:sys_code_exec": 0.4,

        "tool:sys_shell_exec": 0.5,

        "skill:" : 0.2,  # partial match for any skill execution

        "tool:" : 0.1,   # partial match for any tool call

    }



    async def _maybe_auto_approve_review(
        self,
        *,
        tool_name: str,
        tool_args: Optional[Dict[str, Any]],
        gate_message: str,
        risk_class: Optional[str],
        approval_rule_id: Optional[str],
    ) -> Tuple[Optional[PolicyResult], Optional[str], str]:
        """Second-model reviewer for non-floor ASK under auto-approve.

        Returns ``(PolicyResult, None, "")`` on allow/deny, or
        ``(None, reviewer_unsure, detail)`` when fail-closed so the caller parks.
        ``(None, None, "")`` when the reviewer is disabled / unavailable.
        """
        try:
            from core.harness.infrastructure.gates.approval_reviewer import (
                ReviewerVerdict,
                reviewer_enabled,
                review_proposed_action,
                APPROVAL_SOURCE_REVIEWER_ALLOW,
                APPROVAL_SOURCE_REVIEWER_DENY,
                APPROVAL_SOURCE_REVIEWER_UNSURE,
            )
        except ImportError:
            return None, None, ""

        args = tool_args if isinstance(tool_args, dict) else {}
        if not reviewer_enabled(args):
            return None, None, ""

        session_id = str(args.get("_session_id") or args.get("_run_id") or DomainRouter.default_session())
        try:
            result = await review_proposed_action(
                tool_name=tool_name,
                tool_args=args,
                gate_message=gate_message,
                hard_floor=False,
                session_id=session_id,
                risk_class=risk_class,
            )
        except Exception as e:
            logger.debug("approval_reviewer skipped: %s", e, exc_info=True)
            return None, APPROVAL_SOURCE_REVIEWER_UNSURE, "reviewer_error"

        if result.verdict == ReviewerVerdict.ALLOW:
            return (
                PolicyResult(
                    decision=PolicyDecision.ALLOW,
                    reason=f"reviewer_allow — {result.reason}",
                    risk_class=risk_class,
                    approval_source=APPROVAL_SOURCE_REVIEWER_ALLOW,
                    approval_rule_id=approval_rule_id,
                    hard_floor=False,
                ),
                None,
                "",
            )
        if result.verdict == ReviewerVerdict.DENY:
            return (
                PolicyResult(
                    decision=PolicyDecision.DENY,
                    reason=f"reviewer_deny — {result.reason}",
                    risk_class=risk_class,
                    approval_source=APPROVAL_SOURCE_REVIEWER_DENY,
                    approval_rule_id=approval_rule_id,
                    hard_floor=False,
                ),
                None,
                "",
            )
        # unsure / circuit → caller parks for human
        logger.debug(
            "approval_reviewer unsure tool=%s reason=%s circuit=%s",
            tool_name,
            result.reason,
            result.circuit_open,
        )
        return None, APPROVAL_SOURCE_REVIEWER_UNSURE, str(result.reason or "")

    def _allow_if_exemption(
        self,
        *,
        tool_name: str,
        tool_args: Optional[Dict[str, Any]],
        user_id: str = "",
        risk_class: Optional[str] = None,
    ) -> Optional[PolicyResult]:
        """P0-G：具名+未到期豁免 → ALLOW（hard floor 调用方不得使用本方法）。

        Args:
            tool_name: 工具名。
            tool_args: 工具参数。
            user_id: 执行者。
            risk_class: 风险类。
        """
        args = tool_args if isinstance(tool_args, dict) else {}
        try:
            from core.harness.infrastructure.gates.approval_exemption import (
                get_exemption_ledger,
            )

            ex = get_exemption_ledger().lookup(
                tool_name,
                tenant_id=str(args.get("_tenant_id") or args.get("tenant_id") or ""),
                actor_id=str(user_id or args.get("_actor_id") or ""),
            )
            if ex is None:
                return None
            logging.getLogger(__name__).info(
                "approval_exemption allow tool=%s id=%s by=%s expires=%s",
                tool_name,
                ex.exemption_id,
                ex.approved_by,
                ex.expires_at,
            )
            return PolicyResult(
                decision=PolicyDecision.ALLOW,
                risk_class=risk_class,
                approval_source="exemption",
                approval_rule_id=ex.exemption_id,
                reason=f"exemption:{ex.exemption_id}",
            )
        except Exception as e:  # noqa: cleanup-best-effort
            logging.getLogger(__name__).debug(
                "approval_exemption lookup skipped: %s", e, exc_info=True
            )
            return None

    def _approval_required_result(
        self,
        *,
        reason: str,
        tool_name: str,
        tool_args: Optional[Dict[str, Any]],
        user_id: str = "",
        risk_class: Optional[str] = None,
        approval_source: Optional[str] = None,
        approval_rule_id: Optional[str] = None,
        hard_floor: bool = False,
    ) -> PolicyResult:
        """Build APPROVAL_REQUIRED and park to Unattended Inbox when attendance≠attended."""
        args = tool_args if isinstance(tool_args, dict) else {}
        session_id = str(args.get("_session_id") or args.get("_run_id") or user_id or DomainRouter.default_session())
        attendance_raw = args.get("_attendance") or args.get("attendance")
        inbox_item_id: Optional[str] = None
        attendance: Optional[str] = None
        try:
            from core.harness.infrastructure.gates.approval_inbox import (
                get_approval_inbox,
                park_if_unattended,
                refuse_unattended_self_approve,
                normalize_attendance,
            )

            store = get_approval_inbox()
            if attendance_raw is not None:
                attendance = store.set_attendance(session_id, attendance_raw)
            else:
                attendance = store.get_attendance(session_id)

            # Daemon / auto_approve cannot clear hard floors under unattended modes.
            # G2：auto_approve 经可信解析，勿直接信 tool_args。
            try:
                from core.harness.infrastructure.gates.approval_trust import (
                    resolve_tool_approve_flags,
                )

                _aa = bool(resolve_tool_approve_flags(args).auto_approve)
            except Exception:  # noqa: cleanup-best-effort
                _aa = False
            if refuse_unattended_self_approve(
                hard_floor=hard_floor,
                attendance=attendance,
                auto_approve=_aa,
            ):
                logger.debug(
                    "unattended refuse self-approve session=%s hard_floor=%s attendance=%s",
                    session_id,
                    hard_floor,
                    attendance,
                )

            parked = park_if_unattended(
                session_id=session_id,
                title=f"Approve {tool_name}",
                body=reason or "",
                hard_floor=hard_floor,
                tool_name=tool_name,
                tool_call_id=str(args.get("_tool_call_id") or args.get("call_id") or "") or None,
                risk_class=risk_class,
                approval_source=approval_source,
            )
            if parked is not None:
                inbox_item_id = parked.id
                attendance = normalize_attendance(attendance)
                # AUTO attendance resolves immediately — hard floors become DENY.
                if parked.state == "resolved" and parked.resolution == "deny":
                    return PolicyResult(
                        decision=PolicyDecision.DENY,
                        reason=f"inbox_auto_denied:{parked.id} — {reason}",
                        risk_class=risk_class,
                        approval_source=approval_source or "inbox_auto",
                        approval_rule_id=approval_rule_id,
                        hard_floor=bool(hard_floor),
                        inbox_item_id=inbox_item_id,
                        attendance=attendance,
                    )
        except Exception as e:
            logger.debug("approval inbox park skipped: %s", e, exc_info=True)

        return PolicyResult(
            decision=PolicyDecision.APPROVAL_REQUIRED,
            reason=reason,
            risk_class=risk_class,
            approval_source=approval_source,
            approval_rule_id=approval_rule_id,
            hard_floor=bool(hard_floor),
            inbox_item_id=inbox_item_id,
            attendance=attendance,
        )

    def _maybe_override_deny(self, user_id: str, reason: str) -> Optional[PolicyResult]:

        """Phase 22 G3: Allow admin users to override DENY decisions.



        When user is in AIPLAT_DENY_OVERRIDE_USERS whitelist, DENY is

        downgraded to APPROVAL_REQUIRED (pause instead of terminal fail),

        giving the admin a chance to review and approve.

        """

        if self._deny_override_users and (user_id in self._deny_override_users or "*" in self._deny_override_users):

            logger.warning("[DENY_OVERRIDE] user=%s overrides deny: %s", user_id, reason)

            return PolicyResult(

                decision=PolicyDecision.APPROVAL_REQUIRED,

                reason=f"deny_overridden_by_admin: {reason}",

                tenant_id=None,

            )

        return None



    @staticmethod

    def check_route_access(path: str, role: str, method: str = "GET") -> bool:

        """Route-level access control — check if role can access this path.

        Args:
            path: 路径。
            role: role 参数。
            method: method 参数。
        """

        from core.api.core_facade import get_route_permissions, get_method_restrictions

        ROUTE_PERMISSIONS = get_route_permissions()

        METHOD_RESTRICTIONS = get_method_restrictions()

        for route_prefix, allowed_roles in ROUTE_PERMISSIONS.items():  # noqa: boundary

            if path.startswith(route_prefix):

                if role not in allowed_roles:

                    return False

                # Check method restrictions for this role

                role_methods = METHOD_RESTRICTIONS.get(role, {})  # noqa: boundary

                if role_methods:

                    allowed_methods = role_methods.get(route_prefix, [])

                    if allowed_methods:

                        return method.upper() in (m.upper() for m in allowed_methods)

                return True

        # No matching route → allow (backward compatibility, unless method-restricted)

        role_methods = METHOD_RESTRICTIONS.get(role, {})  # noqa: boundary

        if role_methods:

            return method.upper() in ("GET", "HEAD", "OPTIONS")

        return True



    def decide_ontology_approval(self, role: str, tier: str) -> PolicyResult:
        """Single decision for proposal approval. Empty identity is not a grant.

        Args:
            role: role 参数。
            tier: tier 参数。
        """
        role_n = (role or "").strip().lower()
        if not role_n:
            return PolicyResult(decision=PolicyDecision.DENY, reason="identity_missing")
        from core.harness.knowledge.knowledge_ontology import TIER_LOGIC, normalize_tier
        from core.harness.knowledge.versioned_ontology_store import TIER_APPROVAL_ROLES

        tier_n = normalize_tier(tier)
        allowed = TIER_APPROVAL_ROLES.get(tier_n, (TIER_LOGIC,))
        names = {str(item).lower() for item in allowed}
        if "*" in names or role_n in names:
            return PolicyResult(decision=PolicyDecision.ALLOW, reason="tier_allow")
        return PolicyResult(decision=PolicyDecision.DENY, reason="role_not_in_tier")

    @staticmethod

    def _match_tool_rule(rule: Dict[str, Any], tool_name: str, tool_args: Optional[Dict[str, Any]]) -> bool:

        """P1-1: Match rule against tool name + optional params (fnmatch + re support)."""

        import fnmatch

        rule_tool = rule.get("tool", "")

        if not rule_tool:

            return False

        # Tool name match: exact or fnmatch

        if not (rule_tool == tool_name or fnmatch.fnmatch(tool_name, rule_tool)):

            return False

        # Param-level match (optional)

        rule_params = rule.get("params") or {}

        if not rule_params:

            return True

        args = tool_args or {}

        for k, v in rule_params.items():

            actual = str(args.get(k, ""))

            if not fnmatch.fnmatch(actual, str(v)):

                return False

        return True



    def _load_approval_review_policy(self, *, tenant_policy: Optional[Dict[str, Any]]) -> Dict[str, Any]:

        """

        P6-3: approval review strategy (sampling/exception review).



        Tenant policy overrides env defaults.



        Schema (tenant policy):

          policy.approval_review = {

            "mode": "always|sample|risk_sample|never",

            "sample_rate": 0.1,

            "high_risk_always": true,

            "force_list": "tool:repo,skill:danger-*",

            "bypass_list": "tool:skill_find",

            "seed": "optional"

          }

        """

        mode = str(os.getenv("AIPLAT_APPROVAL_REVIEW_MODE", "always") or "always").strip().lower()

        try:

            sample_rate = float(os.getenv("AIPLAT_APPROVAL_SAMPLE_RATE", "0") or "0")

        except Exception:

            sample_rate = 0.0

        high_risk_always = os.getenv("AIPLAT_APPROVAL_HIGH_RISK_ALWAYS", "true").lower() in {"1", "true", "yes", "y"}

        force_list = str(os.getenv("AIPLAT_APPROVAL_FORCE_LIST", "") or "").strip()

        bypass_list = str(os.getenv("AIPLAT_APPROVAL_BYPASS_LIST", "") or "").strip()

        seed = str(os.getenv("AIPLAT_APPROVAL_SAMPLE_SEED", "") or "").strip()



        t = tenant_policy.get("approval_review") if isinstance(tenant_policy, dict) else None

        if isinstance(t, dict):

            if isinstance(t.get("mode"), str) and str(t.get("mode")).strip():

                mode = str(t.get("mode")).strip().lower()

            if t.get("sample_rate") is not None:

                try:

                    sample_rate = float(t.get("sample_rate"))

                except Exception as e:

                    logging.debug(str(e), exc_info=True)

            if isinstance(t.get("high_risk_always"), bool):

                high_risk_always = bool(t.get("high_risk_always"))

            if isinstance(t.get("force_list"), str):

                force_list = str(t.get("force_list")).strip()

            if isinstance(t.get("bypass_list"), str):

                bypass_list = str(t.get("bypass_list")).strip()

            if isinstance(t.get("seed"), str):

                seed = str(t.get("seed")).strip()



        # clamp

        if sample_rate < 0:

            sample_rate = 0.0

        if sample_rate > 1:

            sample_rate = 1.0

        if mode not in {"always", "sample", "risk_sample", "never"}:

            mode = "always"

        return {

            "mode": mode,

            "sample_rate": float(sample_rate),

            "high_risk_always": bool(high_risk_always),

            "force_list": force_list,

            "bypass_list": bypass_list,

            "seed": seed,

        }



    def _match_list(self, operation: str, raw: str) -> bool:

        pats = [p.strip() for p in str(raw or "").split(",") if p.strip()]

        if not pats:

            return False

        for pat in pats:

            try:

                if fnmatch.fnmatch(operation, pat):

                    return True

            except Exception:

                continue

        return False



    def _deterministic_sample(self, *, key: str, rate: float) -> bool:

        """

        Deterministic sampling in [0,1): use sha256(key) mod 10000.

        """

        try:

            h = hashlib.sha256(str(key).encode("utf-8")).hexdigest()

            v = int(h[:8], 16) % 10000

            return v < int(rate * 10000)

        except Exception:

            return False



    async def _maybe_waive_approval(

        self,

        *,

        operation: str,

        force_approval: bool,

        tenant_id: Optional[str],

        policy_version: Optional[int],

        args: Optional[Dict[str, Any]],

    ) -> tuple[bool, Optional[str]]:

        """

        Returns: (new_force_approval, waive_reason_if_any)

        """

        if not force_approval:

            return False, None

        if not isinstance(args, dict):

            return True, None

        # if resuming with explicit approval id, never waive

        if args.get("_approval_request_id"):

            return True, None

        runtime = get_kernel_runtime()

        store = get_tenant_store() or (getattr(runtime, "execution_store", None) if runtime else None)

        tenant_pol = None

        if tenant_id and store and hasattr(store, "get_tenant_policy"):

            try:

                rec = await store.get_tenant_policy(tenant_id=str(tenant_id))

                tenant_pol = rec.get("policy") if isinstance(rec, dict) and isinstance(rec.get("policy"), dict) else None

                if policy_version is None and isinstance(rec, dict) and rec.get("version") is not None:

                    try:

                        policy_version = int(rec.get("version"))

                    except Exception:

                        policy_version = policy_version

            except Exception:

                tenant_pol = None

        # P1-A6: managed policy override — enterprise-mandated keys win over local
        try:
            from aiPlat_platform.auth.schemas_policy import merge_managed_policy
            managed_block = None
            if isinstance(tenant_pol, dict):
                managed_block = tenant_pol.get("_managed") or tenant_pol
            if managed_block:
                tenant_pol = merge_managed_policy(tenant_pol, managed_block)
        except Exception:
            pass  # noqa: managed-policy-optional

        pol = self._load_approval_review_policy(tenant_policy=tenant_pol if isinstance(tenant_pol, dict) else None)

        mode = pol.get("mode")

        # explicit allow/deny lists

        if self._match_list(operation, pol.get("bypass_list")):

            return False, f"bypass_list:{operation}"

        if self._match_list(operation, pol.get("force_list")):

            return True, f"force_list:{operation}"

        if mode == "always":

            return True, None

        if mode == "never":

            return False, f"mode_never:{operation}"



        risk_level = str(args.get("_risk_level") or "").strip().lower()

        if pol.get("high_risk_always") and risk_level in {"high", "critical"}:

            return True, "high_risk_always"



        rate = float(pol.get("sample_rate") or 0.0)

        if rate <= 0:

            return False, "sample_rate_0"

        if rate >= 1:

            return True, "sample_rate_1"



        seed = str(pol.get("seed") or "").strip() or str(tenant_id or "")

        run_id = str(args.get("_run_id") or args.get("_session_id") or "")

        key = f"{seed}:{tenant_id}:{operation}:{run_id}"

        hit = self._deterministic_sample(key=key, rate=rate)

        if mode == "sample":

            return (True, f"sample_hit:{rate}") if hit else (False, f"sample_miss:{rate}")

        # risk_sample: treat non-high as sample; high handled above

        return (True, f"risk_sample_hit:{rate}") if hit else (False, f"risk_sample_miss:{rate}")



    async def check_tool(self, *, user_id: str, tool_name: str, tool_args: Optional[Dict[str, Any]] = None) -> PolicyResult:

        """Single-point permission enforcement for tool execution (§11).

        Args:
            user_id: 用户 ID。
            tool_name: tool_name 参数。
            tool_args: tool_args 参数。
        """

        _args = tool_args if isinstance(tool_args, dict) else {}
        # P0-G G2：生产忽略 tool_args 自持 _auto_approve / _approval_reviewer
        try:
            from core.harness.infrastructure.gates.approval_trust import (
                resolve_tool_approve_flags,
            )

            _flags = resolve_tool_approve_flags(_args)
            _auto_approve = bool(_flags.auto_approve)
            _approval_reviewer = bool(_flags.approval_reviewer)
        except Exception as e:
            logging.debug("approval_trust resolve failed: %s", e, exc_info=True)
            _auto_approve = False
            _approval_reviewer = False
        _risk_class: Optional[str] = None
        _risk_floorish = False
        try:
            from core.harness.infrastructure.gates.risk_class import (
                classify as _classify_risk,
                is_hard_floor_risk,
            )
            _rc = _classify_risk(tool_name)
            _risk_class = _rc.value
            _risk_floorish = is_hard_floor_risk(_rc)
        except Exception as e:
            logging.debug("risk_class classify failed for %s: %s", tool_name, e, exc_info=True)
            _risk_class = None
            _risk_floorish = False

        # Soft-disable still enforces hard floors (OpenWorker parity).
        if self._disable_approvals:
            try:
                from core.harness.infrastructure.gates.approval_gate import (
                    get_approval_gate,
                    ApprovalVerdict,
                    APPROVAL_SOURCE_HARD_FLOOR,
                    APPROVAL_SOURCE_DISABLED,
                )
                floor = get_approval_gate().check_hard_floor(
                    tool_name,
                    _args,
                    user_id=user_id,
                    session_id=str(_args.get("_session_id") or ""),
                )
                if floor.verdict == ApprovalVerdict.ASK:
                    return self._approval_required_result(
                        reason=f"hard_floor:ask — {floor.message}",
                        tool_name=tool_name,
                        tool_args=_args,
                        user_id=user_id,
                        risk_class=_risk_class,
                        approval_source=APPROVAL_SOURCE_HARD_FLOOR,
                        approval_rule_id=floor.rule_id,
                        hard_floor=True,
                    )
                return PolicyResult(
                    decision=PolicyDecision.ALLOW,
                    risk_class=_risk_class,
                    approval_source=APPROVAL_SOURCE_DISABLED,
                )
            except Exception as e:
                # Fail closed: if we cannot evaluate hard floors, do not silently allow.
                logging.warning(
                    "hard_floor check failed under approvals_disabled: %s — deny",
                    e,
                    exc_info=True,
                )
                return PolicyResult(
                    decision=PolicyDecision.APPROVAL_REQUIRED,
                    reason=f"hard_floor:check_failed — {e}",
                    risk_class=_risk_class,
                    approval_source="hard_floor",
                    hard_floor=True,
                )

        # P2-19: ApprovalGate — dangerous command detection before permission check

        try:

            from core.harness.infrastructure.gates.approval_gate import (
                get_approval_gate,
                ApprovalVerdict,
                APPROVAL_SOURCE_GATE_ASK,
                APPROVAL_SOURCE_GATE_DENY,
                APPROVAL_SOURCE_HARD_FLOOR,
            )

            approval_gate = get_approval_gate()

            approval_result = approval_gate.check(

                tool_name=tool_name,

                tool_args=_args,

                user_id=user_id,

                session_id=str(_args.get("_session_id") or ""),

                auto_approve=_auto_approve,

            )

            if approval_result.verdict == ApprovalVerdict.DENY:

                return PolicyResult(

                    decision=PolicyDecision.DENY,

                    reason=f"approval_gate:deny — {approval_result.message}",

                    risk_class=_risk_class,

                    approval_source=approval_result.approval_source or APPROVAL_SOURCE_GATE_DENY,

                    approval_rule_id=approval_result.rule_id,

                    hard_floor=bool(approval_result.hard_floor),

                )

            if approval_result.verdict == ApprovalVerdict.ASK:

                src = (
                    APPROVAL_SOURCE_HARD_FLOOR
                    if approval_result.hard_floor
                    else (approval_result.approval_source or APPROVAL_SOURCE_GATE_ASK)
                )

                if _risk_floorish and approval_result.hard_floor:
                    logging.debug(
                        "hard_floor reinforced by risk_class=%s tool=%s",
                        _risk_class,
                        tool_name,
                    )

                # OpenWorker P2: Auto-Approve reviewer — ASK only, never hard floors.
                park_source = src
                review_detail = ""
                if (
                    not approval_result.hard_floor
                    and (_auto_approve or _approval_reviewer)
                ):
                    reviewed, unsure_src, review_detail = await self._maybe_auto_approve_review(
                        tool_name=tool_name,
                        tool_args=_args,
                        gate_message=str(approval_result.message or ""),
                        risk_class=_risk_class,
                        approval_rule_id=approval_result.rule_id,
                    )
                    if reviewed is not None:
                        return reviewed
                    if unsure_src:
                        park_source = unsure_src

                ask_reason = f"approval_gate:ask — {approval_result.message}"
                if review_detail:
                    ask_reason = f"{ask_reason} ({review_detail})"
                if not approval_result.hard_floor:
                    exempted = self._allow_if_exemption(
                        tool_name=tool_name,
                        tool_args=_args,
                        user_id=user_id,
                        risk_class=_risk_class,
                    )
                    if exempted is not None:
                        return exempted
                return self._approval_required_result(
                    reason=ask_reason,
                    tool_name=tool_name,
                    tool_args=_args,
                    user_id=user_id,
                    risk_class=_risk_class,
                    approval_source=park_source,
                    approval_rule_id=approval_result.rule_id,
                    hard_floor=bool(approval_result.hard_floor),
                )

            # P0-G G1：RiskClass.EXTERNAL 且细规则未命中 → 默认 REQUIRE_APPROVAL
            if (
                approval_result.verdict == ApprovalVerdict.ALLOW
                and str(_risk_class or "") == "external"
            ):
                exempted = self._allow_if_exemption(
                    tool_name=tool_name,
                    tool_args=_args,
                    user_id=user_id,
                    risk_class=_risk_class,
                )
                if exempted is not None:
                    return exempted
                return self._approval_required_result(
                    reason="external_risk_default_require_approval",
                    tool_name=tool_name,
                    tool_args=_args,
                    user_id=user_id,
                    risk_class=_risk_class,
                    approval_source="external_default",
                    hard_floor=False,
                )

        except ImportError:

            logging.debug("ApprovalGate module not available — skipping dangerous command check")

        except Exception as e:

            logging.warning("ApprovalGate check failed: %s — gate remains active", e)

        # ApprovalGate 不可用时仍焊死 EXTERNAL 默认审批（豁免台账可放行）
        if str(_risk_class or "") == "external":
            exempted = self._allow_if_exemption(
                tool_name=tool_name,
                tool_args=_args,
                user_id=user_id,
                risk_class=_risk_class,
            )
            if exempted is not None:
                return exempted
            return self._approval_required_result(
                reason="external_risk_default_require_approval",
                tool_name=tool_name,
                tool_args=_args,
                user_id=user_id,
                risk_class=_risk_class,
                approval_source="external_default",
                hard_floor=False,
            )

        # P1-1: Three-layer rule priority (deny > ask > allow) with param-level matching

        from core.harness.integration import get_permission_manager

        perm_mgr = get_permission_manager()

        rules = getattr(perm_mgr, "_permission_rules", None) or []

        # Sort: deny first, then ask, then allow

        for rule in sorted(rules, key=lambda r: {"deny": 0, "ask": 1, "allow": 2}.get(r.get("action", ""), 99)):

            if not self._match_tool_rule(rule, tool_name, tool_args):

                continue

            if rule["action"] == "deny":

                override = self._maybe_override_deny(user_id, rule.get("reason", "denied by policy"))

                if override:

                    return override

                return PolicyResult(decision=PolicyDecision.DENY, reason=rule.get("reason", "denied by policy"))

            if rule["action"] == "ask":

                return PolicyResult(decision=PolicyDecision.ASK, reason=rule.get("reason", "requires approval"))



        if not perm_mgr.check_permission(user_id, tool_name, Permission.EXECUTE):

            override = self._maybe_override_deny(

                user_id, f"User '{user_id}' lacks EXECUTE permission for tool '{tool_name}'"

            )

            if override:

                return override

            # PR #3: 工具调用被拒绝 — 归因到 D2_tools

            try:

                from core.harness.meta.profile_registry import set_failure_domain

                set_failure_domain("D2_tools")

            except Exception:

                logging.getLogger(__name__).debug('check_tool failed', exc_info=True)
            return PolicyResult(

                decision=PolicyDecision.DENY,

                reason=f"User '{user_id}' lacks EXECUTE permission for tool '{tool_name}'",

            )



        # Architecture boundary check: deny cross-layer file writes

        if tool_name and any(kw in str(tool_name).lower() for kw in ("file_write", "file_edit", "sys_file_write", "sys_file_edit")):

            path = (tool_args or {}).get("path") or (tool_args or {}).get("file") or (tool_args or {}).get("filepath") or ""

            if path and isinstance(path, str):

                arch_violation = _check_arch_boundary(path, tool_name)

                if arch_violation:

                    override = self._maybe_override_deny(user_id, arch_violation)

                    if override:

                        return override

                    return PolicyResult(

                        decision=PolicyDecision.DENY,

                        reason=arch_violation,

                    )

                # Protected paths check: deny writes to security-critical directories

                protected_violation = _check_protected_paths(path)

                if protected_violation:

                    override = self._maybe_override_deny(user_id, f"protected_path: {protected_violation}")

                    if override:

                        return override

                    return PolicyResult(

                        decision=PolicyDecision.DENY,

                        reason=f"protected_path: {protected_violation}",

                    )



        # PR-07: unify policy decisions via policy_engine（同步版）

        tenant_id = (tool_args or {}).get("_tenant_id") if isinstance(tool_args, dict) else None

        policy_version: Optional[int] = None

        force_approval = bool((tool_args or {}).get("_approval_required")) if isinstance(tool_args, dict) else False



        # Skills (OpenCode style): per-skill allow/deny/ask for skill_load.

        # This is evaluated BEFORE reading tenant policy snapshots so that local rule config

        # can immediately hide/deny risky skills and request approval when needed.

        try:

            if str(tool_name).strip().lower() == "skill_load" and isinstance(tool_args, dict):

                sname = str(tool_args.get("name") or tool_args.get("skill") or "").strip()

                from core.apps.tools.skill_tools import resolve_skill_permission

                decision = resolve_skill_permission(sname)

                if decision == "deny":

                    return PolicyResult(

                        decision=PolicyDecision.DENY,

                        reason=f"skill_load denied for '{sname}' by AIPLAT_SKILL_PERMISSION_RULES",

                        tenant_id=str(tenant_id) if tenant_id else None,

                    )

                if decision == "ask":

                    force_approval = True

        except Exception as e:

            logging.debug(str(e), exc_info=True)

            # Security audit §4.1 方案 C: configurable fail mode (default open).
            # Critical path (skill_load rules): open|ask|closed via env.
            # Non-critical always open+audit. Rollback: AIPLAT_POLICY_FAIL_MODE=open.
            _fail_mode = resolve_policy_fail_mode(critical=True)
            _blocked = _fail_mode in ("ask", "closed")
            try:
                from core.services.execution_store import get_execution_store

                _store = get_execution_store()
                if _store is not None and hasattr(_store, "add_audit_log"):
                    await _store.add_audit_log(
                        action="security_degraded",
                        kind="skill_permission_resolver_unavailable",
                        status="warn" if not _blocked else "blocked",
                        tenant_id=str(tenant_id) if tenant_id else None,
                        actor_id=user_id or None,
                        resource_type="tool",
                        resource_id=str(tool_name or "")[:80],
                        detail={
                            "skill": str(locals().get("sname") or "")[:120],
                            "error": str(e)[:200],
                            "fail_mode": _fail_mode,
                            "critical": True,
                            "blocked": _blocked,
                            "note": (
                                f"fail-{_fail_mode}: skill deny/ask rule skipped "
                                "(policy infra unavailable)"
                            ),
                        },
                    )
            except Exception:
                pass  # noqa: cleanup-best-effort — audit is best-effort
            if _fail_mode == "closed":
                return PolicyResult(
                    decision=PolicyDecision.DENY,
                    reason=(
                        "skill_load permission resolver unavailable "
                        "(AIPLAT_POLICY_FAIL_MODE=closed)"
                    ),
                    tenant_id=str(tenant_id) if tenant_id else None,
                )
            if _fail_mode == "ask":
                force_approval = True

        try:

            runtime = get_kernel_runtime()

            store = get_tenant_store() or (getattr(runtime, "execution_store", None) if runtime else None)

            if os.getenv("AIPLAT_POLICY_ENGINE", "1").lower() not in ("0", "false", "no", "n"):

                # Read policy snapshot (store) and evaluate locally.

                pol = None

                if tenant_id and store:

                    try:

                        if hasattr(store, "get_tenant_policy"):

                            rec = await store.get_tenant_policy(tenant_id=str(tenant_id))

                            if isinstance(rec, dict):

                                pol = rec.get("policy") if isinstance(rec.get("policy"), dict) else None

                                try:

                                    policy_version = int(rec.get("version")) if rec.get("version") is not None else None

                                except Exception:

                                    policy_version = None

                    except Exception:

                        pol = None

                ev = evaluate_tool_policy_snapshot(

                    policy=pol if isinstance(pol, dict) else None,

                    policy_version=policy_version,

                    tenant_id=str(tenant_id) if tenant_id else None,

                    actor_id=user_id,

                    actor_role=(tool_args or {}).get("_actor_role") if isinstance(tool_args, dict) else None,

                    tool_name=str(tool_name),

                    tool_args=tool_args if isinstance(tool_args, dict) else None,

                )

                if ev.decision == EngineDecision.DENY:

                    return PolicyResult(

                        decision=PolicyDecision.DENY,

                        reason=ev.reason,

                        tenant_id=ev.tenant_id,

                        policy_version=policy_version,

                    )

                if ev.decision == EngineDecision.APPROVAL_REQUIRED:

                    force_approval = True

        except Exception as e:

            # Fail-open for compatibility.

            logging.debug(str(e), exc_info=True)



        # P6-3: approval sampling/exception review (best-effort)

        waive_reason = None

        try:

            force_approval, waive_reason = await self._maybe_waive_approval(

                operation=f"tool:{tool_name}",

                force_approval=force_approval,

                tenant_id=str(tenant_id) if tenant_id else None,

                policy_version=policy_version,

                args=tool_args if isinstance(tool_args, dict) else None,

            )

        except Exception:

            waive_reason = None



        # If no approval required, allow immediately (even when enforce flag is on).

        if not force_approval:

            # best-effort observability

            try:

                runtime = get_kernel_runtime()

                store = getattr(runtime, "execution_store", None) if runtime else None

                rid = (tool_args or {}).get("_run_id") if isinstance(tool_args, dict) else None

                if store and rid and waive_reason:

                    await store.append_run_event(

                        run_id=str(rid),

                        event_type="approval_waived",

                        trace_id=None,

                        tenant_id=str(tenant_id) if tenant_id else None,

                        payload={"operation": f"tool:{tool_name}", "reason": waive_reason, "policy_version": policy_version},

                    )

            except Exception as e:

                logging.debug(str(e), exc_info=True)

            return PolicyResult(decision=PolicyDecision.ALLOW)



        runtime = get_kernel_runtime()

        approval_mgr = getattr(runtime, "approval_manager", None) if runtime else None

        if not approval_mgr:

            # If approval is being enforced (explicitly or via tenant policy), fail-closed.

            if force_approval:

                return PolicyResult(

                    decision=PolicyDecision.APPROVAL_REQUIRED,

                    reason=f"Tool '{tool_name}' requires approval (approval manager not initialized)",

                    tenant_id=str(tenant_id) if tenant_id else None,

                    policy_version=policy_version,

                )

            return PolicyResult(decision=PolicyDecision.ALLOW)



        # If caller provides an approval_request_id, honor it (resume semantics).

        approval_request_id = (tool_args or {}).get("_approval_request_id") if isinstance(tool_args, dict) else None

        if approval_request_id:

            try:

                req = None

                if hasattr(approval_mgr, "get_request_async"):

                    req = await approval_mgr.get_request_async(str(approval_request_id))

                else:

                    req = approval_mgr.get_request(str(approval_request_id))

                if not req:

                    return PolicyResult(

                        decision=PolicyDecision.APPROVAL_REQUIRED,

                        reason=f"Approval request not found: {approval_request_id}",

                        approval_request_id=str(approval_request_id),

                    )

                status = getattr(req, "status", None)

                # Approved / auto-approved -> allow

                from core.harness.infrastructure.approval.types import RequestStatus



                if status in (RequestStatus.APPROVED, RequestStatus.AUTO_APPROVED):

                    return PolicyResult(decision=PolicyDecision.ALLOW)

                if status == RequestStatus.PENDING:

                    return PolicyResult(

                        decision=PolicyDecision.APPROVAL_REQUIRED,

                        reason=f"Tool '{tool_name}' requires approval",

                        approval_request_id=str(approval_request_id),

                    )

                # Rejected / cancelled / expired -> deny

                return PolicyResult(

                    decision=PolicyDecision.DENY,

                    reason=f"Approval not granted: status={status.value if status else status}",

                    approval_request_id=str(approval_request_id),

                )

            except Exception:

                # Fail-open in Phase 3 for compatibility.

                return PolicyResult(decision=PolicyDecision.ALLOW)



        try:

            from core.harness.infrastructure.approval import ApprovalContext, RequestStatus

            from core.harness.infrastructure.approval.types import ApprovalRule, RuleType



            ctx = ApprovalContext(

                session_id=str((tool_args or {}).get("_session_id", "default")),

                user_id=user_id,

                operation=f"tool:{tool_name}",

                operation_context={"tool": tool_name, "args": tool_args or {}},

                metadata={

                    "tool_name": tool_name,

                    "risk_level": (tool_args or {}).get("_risk_level"),

                    "risk_weight": (tool_args or {}).get("_risk_weight"),

                    # PR-08: identity/run linkage for approval hub & replay

                    "tenant_id": (tool_args or {}).get("_tenant_id"),

                    "actor_id": user_id,

                    "actor_role": (tool_args or {}).get("_actor_role"),

                    "session_id": str((tool_args or {}).get("_session_id", "default")),

                    "run_id": (tool_args or {}).get("_run_id"),

                    # Plan fields (MVP)

                    "system_run_plan": {

                        "type": "tool_call",

                        "tool": tool_name,

                        "args": tool_args or {},

                    },

                },

            )

            # PR-08: when force_approval is true, ensure a matching rule exists (otherwise manager auto-approves).

            if force_approval:

                try:

                    rid = f"tool_force_approval:{tool_name}"

                    approval_mgr.register_rule(

                        ApprovalRule(

                            rule_id=rid,

                            rule_type=RuleType.SENSITIVE_OPERATION,

                            name=f"工具调用审批：{tool_name}",

                            description=f"tool:{tool_name} requires approval",

                            priority=1,

                            metadata={"sensitive_operations": [ctx.operation]},

                        )

                    )

                except Exception as e:

                    logging.debug(str(e), exc_info=True)

            req = approval_mgr.check_and_request(ctx)

            # Ensure request metadata includes risk fields (ApprovalManager persists metadata).

            try:

                if hasattr(req, "metadata") and isinstance(ctx.metadata, dict):

                    req.metadata = dict(getattr(req, "metadata", {}) or {})

                    req.metadata.setdefault("risk_level", ctx.metadata.get("risk_level"))

                    req.metadata.setdefault("risk_weight", ctx.metadata.get("risk_weight"))

                    req.metadata.setdefault("tool_name", ctx.metadata.get("tool_name"))

            except Exception as e:

                logging.debug(str(e), exc_info=True)

            status = getattr(req, "status", None)

            if status in (RequestStatus.PENDING, RequestStatus.REJECTED):

                return PolicyResult(

                    decision=PolicyDecision.APPROVAL_REQUIRED,

                    reason=f"Tool '{tool_name}' requires approval",

                    approval_request_id=getattr(req, "request_id", None) or getattr(req, "id", None),

                )

        except Exception:

            # Fail-open in Phase 3 for compatibility.

            return PolicyResult(decision=PolicyDecision.ALLOW)



        # v3.0: adaptive security — escalate risk if user has elevated risk score

        if self._adaptive_mode:

            risk = self._compute_risk_score(user_id, f"tool:{tool_name}")

            if risk > 0.8:

                return PolicyResult(decision=PolicyDecision.APPROVAL_REQUIRED,

                                   reason=f"elevated_risk:{risk:.2f}")


        return PolicyResult(decision=PolicyDecision.ALLOW)


    # ══════════════════════════════════════════════════════════════
    # Phase 42: check_tool_3d — 三维权限融合 (Role × Purpose × Marking)
    # ══════════════════════════════════════════════════════════════

    async def check_tool_3d(
        self,
        *,
        user_id: str,
        tool_name: str,
        tool_args: Optional[Dict[str, Any]] = None,
        purpose_id: str = "general",
        role: str = "",
        marking_level: int = 1,              # PUBLIC=1 INTERNAL=2 CONFIDENTIAL=3 RESTRICTED=4
        trace_context: Optional[Dict[str, Any]] = None,
    ) -> PolicyResult:
        """三维权限融合检查: Role ∩ Purpose ∩ Marking.

        Args:
            user_id: 用户 ID。
            tool_name: tool_name 参数。
            tool_args: tool_args 参数。
            purpose_id: purpose 标识。
            role: role 参数。
            marking_level: marking_level 参数。
            trace_context: trace_context 参数。
        """
        # Dimension 1: Standard RBAC (Role) check
        result = await self.check_tool(
            user_id=user_id, tool_name=tool_name, tool_args=tool_args
        )
        if result.decision != PolicyDecision.ALLOW:
            return result

        # Dimension 2: Purpose constraint
        try:
            from core.harness.infrastructure.gates.purpose_registry import PurposeRegistry

            purpose_reg = PurposeRegistry.instance()
            purpose_check = purpose_reg.check_tool(
                purpose_id, tool_name, role=role, marking_level=marking_level
            )

            if not purpose_check["allowed"]:
                return PolicyResult(
                    decision=PolicyDecision.DENY,
                    reason=f"Layer-Purpose: {purpose_check['reason']}",
                    scope=getattr(result, "scope", PolicyScope.SESSION),
                )

            if purpose_check.get("require_approval"):
                return PolicyResult(
                    decision=PolicyDecision.APPROVAL_REQUIRED,
                    reason=f"Layer-Purpose: approval required for purpose '{purpose_id}'",
                    scope=getattr(result, "scope", PolicyScope.SESSION),
                )

        except ImportError:  # noqa: optional-dependency
            pass  # Purpose Registry not available → fall through
        except Exception as e:
            logging.getLogger(__name__).debug("Purpose check failed, allowing: %s", e)

        # Dimension 3: Marking clearance on tool args
        if trace_context:
            try:
                from core.harness.infrastructure.gates.marking_propagation import check_tool_args_markings

                marking_max = trace_context.get("_max_marking_level", marking_level)
                allowed, reason = check_tool_args_markings(
                    tool_args, max_allowed_level=marking_max,
                    collection_id=trace_context.get("collection_id") or DomainRouter.default_collection(),
                )
                if not allowed:
                    return PolicyResult(
                        decision=PolicyDecision.DENY,
                        reason=f"Layer-Marking: {reason}",
                        scope=getattr(result, "scope", PolicyScope.SESSION),
                    )
            except ImportError:  # noqa: optional-dependency
                pass
            except Exception as e:
                logging.getLogger(__name__).debug("Marking check failed, allowing: %s", e)

        return result


    async def check_skill(self, *, user_id: str, skill_name: str, skill_args: Optional[Dict[str, Any]] = None) -> PolicyResult:

        """Governance for executable skills.

        Args:
            user_id: 用户 ID。
            skill_name: skill_name 参数。
            skill_args: skill_args 参数。
        """

        args = skill_args if isinstance(skill_args, dict) else {}

        if self._disable_approvals:

            return PolicyResult(decision=PolicyDecision.ALLOW)



        # Permission check (consistent with tools). For unit/internals with no request context, fail-open.

        try:

            from core.harness.kernel.execution_context import get_active_request_context



            if get_active_request_context() is not None:

                from core.harness.integration import get_permission_manager

                perm_mgr = get_permission_manager()

                if not perm_mgr.check_permission(user_id, str(skill_name or ""), Permission.EXECUTE):

                    return PolicyResult(

                        decision=PolicyDecision.DENY,

                        reason=f"User '{user_id}' lacks EXECUTE permission for skill '{skill_name}'",

                    )

        except Exception as e:

            # Policy infra degraded while request context present / import failed.
            # Critical skill EXECUTE path: respect fail_mode; non-context stays open.
            logging.debug(str(e), exc_info=True)
            _fail_mode = resolve_policy_fail_mode(critical=True)
            try:
                from core.services.execution_store import get_execution_store
                _store = get_execution_store()
                if _store is not None and hasattr(_store, "add_audit_log"):
                    await _store.add_audit_log(
                        action="security_degraded",
                        kind="skill_permission_check_unavailable",
                        status="warn" if _fail_mode == "open" else "blocked",
                        actor_id=user_id or None,
                        resource_type="skill",
                        resource_id=str(skill_name or "")[:80],
                        detail={
                            "error": str(e)[:200],
                            "fail_mode": _fail_mode,
                            "critical": True,
                            "blocked": _fail_mode in ("ask", "closed"),
                            "note": f"fail-{_fail_mode}: skill permission check skipped",
                        },
                    )
            except Exception:
                pass  # noqa: cleanup-best-effort — audit is best-effort
            if _fail_mode == "closed":
                return PolicyResult(
                    decision=PolicyDecision.DENY,
                    reason=(
                        "skill permission check unavailable "
                        "(AIPLAT_POLICY_FAIL_MODE=closed)"
                    ),
                )
            if _fail_mode == "ask":
                force_approval = True
                # force_approval applied below after args init — set sentinel
                args = dict(args)
                args["_approval_required"] = True

        tenant_id = args.get("_tenant_id")

        policy_version: Optional[int] = None

        force_approval = bool(args.get("_approval_required"))



        # P6-3: approval sampling/exception review (best-effort)

        waive_reason = None

        try:

            force_approval, waive_reason = await self._maybe_waive_approval(

                operation=f"skill:{skill_name}",

                force_approval=force_approval,

                tenant_id=str(tenant_id) if tenant_id else None,

                policy_version=policy_version,

                args=args if isinstance(args, dict) else None,

            )

        except Exception:

            waive_reason = None



        if not force_approval:

            try:

                runtime = get_kernel_runtime()

                store = getattr(runtime, "execution_store", None) if runtime else None

                rid = args.get("_run_id") if isinstance(args, dict) else None

                if store and rid and waive_reason:

                    await store.append_run_event(

                        run_id=str(rid),

                        event_type="approval_waived",

                        trace_id=None,

                        tenant_id=str(tenant_id) if tenant_id else None,

                        payload={"operation": f"skill:{skill_name}", "reason": waive_reason, "policy_version": policy_version},

                    )

            except Exception as e:

                logging.debug(str(e), exc_info=True)

            return PolicyResult(decision=PolicyDecision.ALLOW)



        runtime = get_kernel_runtime()

        approval_mgr = getattr(runtime, "approval_manager", None) if runtime else None

        if not approval_mgr:

            if force_approval:

                return PolicyResult(

                    decision=PolicyDecision.APPROVAL_REQUIRED,

                    reason=f"Skill '{skill_name}' requires approval (approval manager not initialized)",

                    tenant_id=str(tenant_id) if tenant_id else None,

                    policy_version=policy_version,

                )

            return PolicyResult(decision=PolicyDecision.ALLOW)



        approval_request_id = args.get("_approval_request_id")

        if approval_request_id:

            try:

                req = None

                if hasattr(approval_mgr, "get_request_async"):

                    req = await approval_mgr.get_request_async(str(approval_request_id))

                else:

                    req = approval_mgr.get_request(str(approval_request_id))

                if not req:

                    return PolicyResult(

                        decision=PolicyDecision.APPROVAL_REQUIRED,

                        reason=f"Approval request not found: {approval_request_id}",

                        approval_request_id=str(approval_request_id),

                    )

                status = getattr(req, "status", None)

                from core.harness.infrastructure.approval.types import RequestStatus



                if status in (RequestStatus.APPROVED, RequestStatus.AUTO_APPROVED):

                    return PolicyResult(decision=PolicyDecision.ALLOW)

                if status == RequestStatus.PENDING:

                    return PolicyResult(

                        decision=PolicyDecision.APPROVAL_REQUIRED,

                        reason=f"Skill '{skill_name}' requires approval",

                        approval_request_id=str(approval_request_id),

                    )

                return PolicyResult(

                    decision=PolicyDecision.DENY,

                    reason=f"Approval not granted: status={status.value if status else status}",

                    approval_request_id=str(approval_request_id),

                )

            except Exception:

                return PolicyResult(decision=PolicyDecision.ALLOW)



        try:

            from core.harness.infrastructure.approval import ApprovalContext, RequestStatus

            from core.harness.infrastructure.approval.types import ApprovalRule, RuleType



            ctx = ApprovalContext(

                session_id=str(args.get("_session_id", "default")),

                user_id=user_id,

                operation=f"skill:{skill_name}",

                operation_context={"skill": skill_name, "args": args},

                metadata={

                    "skill_name": skill_name,

                    "tenant_id": tenant_id,

                    "actor_id": user_id,

                    "actor_role": args.get("_actor_role"),

                    "session_id": str(args.get("_session_id", "default")),

                    "run_id": args.get("_run_id"),

                    "system_run_plan": {"type": "skill_call", "skill": skill_name, "args": args},

                },

            )

            if force_approval:

                try:

                    rid = f"skill_force_approval:{skill_name}"

                    approval_mgr.register_rule(

                        ApprovalRule(

                            rule_id=rid,

                            rule_type=RuleType.SENSITIVE_OPERATION,

                            name=f"技能调用审批：{skill_name}",

                            description=f"skill:{skill_name} requires approval",

                            priority=1,

                            metadata={"sensitive_operations": [ctx.operation]},

                        )

                    )

                except Exception as e:

                    logging.debug(str(e), exc_info=True)

            req = approval_mgr.check_and_request(ctx)

            status = getattr(req, "status", None)

            if status in (RequestStatus.PENDING, RequestStatus.REJECTED):

                return PolicyResult(

                    decision=PolicyDecision.APPROVAL_REQUIRED,

                    reason=f"Skill '{skill_name}' requires approval",

                    approval_request_id=getattr(req, "request_id", None) or getattr(req, "id", None),

                )

        except Exception:

            return PolicyResult(decision=PolicyDecision.ALLOW)



        # v3.0: adaptive security — escalate risk for high-risk skill users

        if self._adaptive_mode:

            risk = self._compute_risk_score(user_id, f"skill:{skill_name}")

            if risk > 0.8:

                return PolicyResult(decision=PolicyDecision.APPROVAL_REQUIRED,

                                   reason=f"elevated_risk:{risk:.2f}")


        return PolicyResult(decision=PolicyDecision.ALLOW)



    async def check_agent(self, *, user_id: str, agent_id: str, agent_args: Optional[Dict[str, Any]] = None) -> PolicyResult:

        """Governance for agent execution. Enforces RBAC permission + optional approval sampling.

        Args:
            user_id: 用户 ID。
            agent_id: Agent ID。
            agent_args: agent_args 参数。
        """

        args = agent_args if isinstance(agent_args, dict) else {}

        if self._disable_approvals:

            return PolicyResult(decision=PolicyDecision.ALLOW)

        try:

            from core.harness.kernel.execution_context import get_active_request_context

            if get_active_request_context() is not None:

                from core.harness.integration import get_permission_manager

                perm_mgr = get_permission_manager()

                if not perm_mgr.check_permission(user_id, str(agent_id or ""), Permission.EXECUTE):

                    return PolicyResult(decision=PolicyDecision.DENY, reason=f"User '{user_id}' lacks EXECUTE permission for agent '{agent_id}'")

        except Exception as e:

            logging.debug(str(e), exc_info=True)

        force_approval = bool(args.get("_approval_required"))

        try:

            force_approval, _ = await self._maybe_waive_approval(operation=f"agent:{agent_id}", force_approval=force_approval,

                tenant_id=str(args.get("_tenant_id")) if args.get("_tenant_id") else None,

                args=args if isinstance(args, dict) else None)

        except Exception as e:

            logging.debug(str(e), exc_info=True)

        if not force_approval:

            return PolicyResult(decision=PolicyDecision.ALLOW)

        # Approval flow (same as check_skill)

        runtime = get_kernel_runtime()

        approval_mgr = getattr(runtime, "approval_manager", None) if runtime else None

        if not approval_mgr:

            return PolicyResult(decision=PolicyDecision.ALLOW) if not force_approval else PolicyResult(decision=PolicyDecision.APPROVAL_REQUIRED, reason=f"Agent '{agent_id}' requires approval")

        try:

            from core.harness.infrastructure.approval.types import ApprovalContext

            req = approval_mgr.check_and_request(ApprovalContext(

                operation=f"agent:{agent_id}", user_id=user_id,

                tenant_id=str(args.get("_tenant_id")) if args.get("_tenant_id") else None,

                metadata={"agent_id": str(agent_id)}))

            status = getattr(req, "status", None)

            from core.harness.infrastructure.approval.types import RequestStatus

            if status in (RequestStatus.PENDING, RequestStatus.REJECTED):

                return PolicyResult(decision=PolicyDecision.APPROVAL_REQUIRED, reason=f"Agent '{agent_id}' requires approval",

                    approval_request_id=getattr(req, "request_id", None) or getattr(req, "id", None))

        except Exception:

            return PolicyResult(decision=PolicyDecision.ALLOW)

        return PolicyResult(decision=PolicyDecision.ALLOW)



    async def check_workflow(self, *, user_id: str, workflow_id: str, workflow_args: Optional[Dict[str, Any]] = None) -> PolicyResult:

        """Governance for workflow execution. Enforces RBAC permission + optional approval.

        Args:
            user_id: 用户 ID。
            workflow_id: workflow 标识。
            workflow_args: workflow_args 参数。
        """

        args = workflow_args if isinstance(workflow_args, dict) else {}

        if self._disable_approvals:

            return PolicyResult(decision=PolicyDecision.ALLOW)

        try:

            from core.harness.kernel.execution_context import get_active_request_context

            if get_active_request_context() is not None:

                from core.harness.integration import get_permission_manager

                perm_mgr = get_permission_manager()

                if not perm_mgr.check_permission(user_id, str(workflow_id or ""), Permission.EXECUTE):

                    return PolicyResult(decision=PolicyDecision.DENY, reason=f"User '{user_id}' lacks EXECUTE permission for workflow '{workflow_id}'")

        except Exception as e:

            logging.debug(str(e), exc_info=True)

        force_approval = bool(args.get("_approval_required"))

        try:

            force_approval, _ = await self._maybe_waive_approval(operation=f"workflow:{workflow_id}", force_approval=force_approval,

                tenant_id=str(args.get("_tenant_id")) if args.get("_tenant_id") else None,

                args=args if isinstance(args, dict) else None)

        except Exception as e:

            logging.debug(str(e), exc_info=True)

        if not force_approval:

            return PolicyResult(decision=PolicyDecision.ALLOW)

        return PolicyResult(decision=PolicyDecision.APPROVAL_REQUIRED, reason=f"Workflow '{workflow_id}' requires approval")



    async def check_execute(self, *, user_id: str, resource_id: str) -> PolicyResult:

        """ACL EXECUTE 判定（HTTP/router 经此单点，禁止直调 perm_mgr）。

        无 ActiveRequestContext 门控——与既有 graph HTTP resume 语义一致
        （非 system 用户始终判定，不因缺请求上下文 fail-open）。

        Args:
            user_id: 用户 ID。
            resource_id: 资源 ID（如 ``graph:name`` / ``graph_run:id``）。

        Returns:
            ALLOW 或 DENY。
        """

        if self._disable_approvals:

            return PolicyResult(decision=PolicyDecision.ALLOW)

        from core.harness.integration import get_permission_manager

        perm_mgr = get_permission_manager()

        if not perm_mgr.check_permission(user_id, str(resource_id or ""), Permission.EXECUTE):

            return PolicyResult(

                decision=PolicyDecision.DENY,

                reason=(

                    f"User '{user_id}' lacks EXECUTE permission "

                    f"for '{resource_id}'"

                ),

            )

        return PolicyResult(decision=PolicyDecision.ALLOW)



    def check_http_rbac(
        self,
        *,
        actor_role: Optional[str],
        action: str,
        resource_type: str,
    ) -> PolicyResult:

        """HTTP 角色 RBAC 判定（经 PolicyGate 单点，禁止 deps/guard 直调 rbac）。

        包装 ``core.security.rbac.check_permission``；不读 ``_disable_approvals``
        （与既有 HTTP enforce/warn 语义一致）。

        Args:
            actor_role: 角色（空则 normalize 为 viewer）。
            action: RBAC action（execute/resume/redo/...）。
            resource_type: 资源类型（run/agent/...）。

        Returns:
            ALLOW 或 DENY（``reason`` 透传 RBACDecision.reason）。
        """

        from core.security.rbac import check_permission as rbac_check_permission

        decision = rbac_check_permission(
            actor_role=actor_role, action=action, resource_type=resource_type
        )

        if decision.allowed:

            return PolicyResult(decision=PolicyDecision.ALLOW, reason=decision.reason)

        return PolicyResult(decision=PolicyDecision.DENY, reason=decision.reason)





async def check_stage_ontology_guard(

    stage: Any,

    state: Dict[str, Any],

    collection_id: str = DomainRouter.default_collection(),

) -> Optional[str]:

    u"""Check ontology constraints before pipeline stage execution.



    Returns violation reason string if blocked, None if allowed.

    Currently enforces:

      - A1: ConceptPage must have at least one valid KB document source.

      - Unresolved contradictions in entities the stage depends on.



    Args:

        stage: PipelineStageConfig instance.

        state: pipeline state dict.

        collection_id: wiki collection scope.



    Returns:

        Violation string or None.

    """

    AI = "http://aiplat.local/knowledge#"

    ontology_class = getattr(stage, 'ontology_class', '') or ''

    ontology_relations = getattr(stage, 'ontology_relations', None) or []



    if not ontology_class:

        return None  # stage not producing ontology entities — skip



    # A1 guard: ConceptPage must reference existing KB documents

    if ontology_class == "ConceptPage":

        for rel in ontology_relations:

            if not isinstance(rel, dict):

                continue

            target_doc = rel.get("target_kb_doc", "")

            if not target_doc:

                continue



            # Check if KBDocument exists in onto A-Box

            try:

                from core.harness.knowledge.knowledge_ontology import get_ontology

                onto = get_ontology()

                kb_uri = f"{AI}{target_doc}"

                alias_uri = f"{AI}kb:{target_doc.lstrip('kb:')}"



                exists = any(

                    t.predicate == "rdf:type"

                    and f"{AI}KBDocument" in t.object

                    and t.subject in (kb_uri, alias_uri)

                    for t in onto.triples

                )



                if not exists:

                    return (

                        f"Ontology A1 violation: KB document '{target_doc}' not registered. "

                        f"Stage '{getattr(stage, 'id', '?')}' would produce a source-less ConceptPage."

                    )

            except Exception as e:

                return f"Ontology guard: failed to check KB document existence — {e}"



    # Contradiction guard: warn if dependencies reference contradicted entities

    input_artifacts = getattr(stage, 'input_artifacts', None) or []

    if input_artifacts:

        try:

            from core.harness.knowledge.knowledge_ontology import get_ontology

            AI = "http://aiplat.local/knowledge#"

            onto = get_ontology()

            contradicted = {

                t.subject.replace(AI, "")

                for t in onto.triples

                if t.predicate == f"{AI}lifecycleState"

                and t.object.strip('"') == "contradicted"

            }



            for art_key in input_artifacts:

                art = state.get(art_key)

                if isinstance(art, dict):

                    for ref_title in art.values():

                        if isinstance(ref_title, str) and ref_title in contradicted:

                            # Warning only — don't block execution

                            import logging

                            logging.getLogger("policy_gate").warning(

                                "Ontology: stage %s depends on contradicted entity '%s'",

                                getattr(stage, 'id', '?'), ref_title,

                            )

        except Exception as e:

            logging.debug(str(e), exc_info=True)



    return None





async def check_kb_access(

    entity_uri: str,

    action: str,

    actor_role: str = "",

    actor_scopes: Optional[List[str]] = None,

    tenant_id: str = DomainRouter.default_tenant(),

    collection_id: str = DomainRouter.default_collection(),

) -> PolicyResult:

    """Three-layer fused permission computation for knowledge base access.

    Args:
        entity_uri: entity_uri 参数。
        action: action 参数。
        actor_role: actor_role 参数。
        actor_scopes: actor_scopes 参数。
        tenant_id: 租户 ID。
        collection_id: collection 标识。
    """

    actor_scopes = actor_scopes or []

    actor_scopes_set = set(actor_scopes)



    # Layer 1: RBAC scope check

    action_scope_map = {

        "read": ["kb:read", "agent:read", "skill:read"],

        "read_body": ["kb:read", "agent:read"],

        "cite": ["kb:read", "agent:execute"],

        "update": ["kb:write"],

        "state_change": ["kb:write"],

        "delete": ["kb:write"],

        "admin": ["admin"],

    }

    required_scopes = set(action_scope_map.get(action, ["kb:read"]))

    if "admin" not in actor_scopes_set:

        if required_scopes and not (required_scopes & actor_scopes_set):

            return PolicyResult(

                decision=PolicyDecision.DENY,

                reason=f"Layer1-RBAC: lacks scopes {sorted(required_scopes)} (has {sorted(actor_scopes_set)})",

            )



    # Layer 2: Markings check

    try:

        from core.harness.knowledge.knowledge_markings import (

            load_markings_config, resolve_effective_markings, MarkingLevel,

        )

        from core.harness.knowledge.knowledge_ontology import get_ontology



        marking_config = load_markings_config(collection_id)

        onto = get_ontology()

        effective, _traces = resolve_effective_markings(

            entity_uri, marking_config, onto.triples, max_depth=5,

        )

        for m in effective:

            if m.level >= MarkingLevel.INTERNAL:

                required_scope = m.scope or f"kb:read:{m.label.lower()}"

                if "admin" not in actor_scopes_set and required_scope not in actor_scopes_set:

                    return PolicyResult(

                        decision=PolicyDecision.DENY,

                        reason=(

                            f"Layer2-Marking: entity requires scope '{required_scope}' "

                            f"due to '{m.label}' (level={m.level.name}"

                            f", from {m.propagated_from or 'direct'})"

                        ),

                    )

    except Exception as e:

        logger.warning("Marking check failed for %s: %s", entity_uri, str(e)[:200])



    # Layer 3: Per-object permission (optional — only enforced when explicitly defined)

    try:

        from core.policy.object_permission import check_object_permission

        from core.policy.object_permission import _load as _load_perms

        all_perms = _load_perms(collection_id)

        entity_has_rules = any(p.entity_uri == entity_uri for p in all_perms)

        if entity_has_rules and not check_object_permission(

            entity_uri, actor_role, action,

            tenant_id=tenant_id, collection_id=collection_id,

        ):

            return PolicyResult(

                decision=PolicyDecision.DENY,

                reason=(

                    f"Layer3-ObjectPerm: no permission for "

                    f"role='{actor_role}' action='{action}' on '{entity_uri}'"

                ),

            )

    except Exception as e:

        logger.warning("Object permission check failed for %s: %s", entity_uri, str(e)[:200])



    return PolicyResult(decision=PolicyDecision.ALLOW)



