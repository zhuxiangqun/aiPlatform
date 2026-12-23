"""P0-G G2：签批可信源 — tool_args 自持开关与审批人解析规则。

职责：生产/预发忽略模型经 tool_args 传入的 ``_auto_approve`` /
``_approval_reviewer``；本地/测试可放行但打标。HTTP 审批人解析见 platform
``resolve_approval_actor``（本模块提供无身份时的拒批判定）。

非目标：不重写 PolicyGate；不替代 G1 规则目录。

读序：``docs/architecture/plans/p0g-a3-approval-trust-design.md``。
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

_TRUTHY = frozenset({"1", "true", "yes", "on", "y"})


def _truthy(raw: Any) -> bool:
    return str(raw or "").strip().lower() in _TRUTHY


def _reviewer_env_on() -> bool:
    return _truthy(os.getenv("AIPLAT_APPROVAL_REVIEWER"))


def _tool_args_allowlist_on() -> bool:
    """运维显式允许生产侧读 tool_args 自持标志（默认关）。"""
    return _truthy(os.getenv("AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS"))


def _runtime_profile() -> str:
    """与 policy_gate.resolve_runtime_profile 同口径；本地实现避免循环导入。"""
    raw = (os.getenv("AIPLAT_PROFILE") or os.getenv("AIPLAT_ENV") or "").strip().lower()
    if raw in ("production", "prod"):
        return "production"
    if raw in ("staging", "stage", "preprod"):
        return "staging"
    if raw in ("development", "dev", "local", "test"):
        return "development"
    return raw


@dataclass(frozen=True)
class ToolApproveFlags:
    """PolicyGate 用的有效自批/评审开关。

    Attributes:
        auto_approve: 是否按 auto_approve 路径放宽 MEDIUM。
        approval_reviewer: 是否启用第二模型评审器。
        ignored_client_flags: 是否丢弃了 tool_args 内客户端标志。
        source: 决议来源标签（审计）。
    """

    auto_approve: bool = False
    approval_reviewer: bool = False
    ignored_client_flags: bool = False
    source: str = "none"


def resolve_tool_approve_flags(
    tool_args: Optional[Dict[str, Any]] = None,
    *,
    profile: Optional[str] = None,
) -> ToolApproveFlags:
    """解析 tool 调用是否允许自批 / 自动评审。

    生产/预发：忽略 tool_args 中 ``_auto_approve`` / ``_approval_reviewer``，
    除非 ``AIPLAT_APPROVAL_REVIEWER=1`` **且**
    ``AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS=1``。仅 env 开评审器时
    ``approval_reviewer=True`` 且 ``auto_approve`` 仍为 False（须人审或评审器）。

    开发/测试：允许 tool_args，source 标 ``dev_auto_approve``。

    Args:
        tool_args: 工具参数（可能含模型伪造字段）。
        profile: 可选覆盖；默认读 ``AIPLAT_PROFILE`` / ``AIPLAT_ENV``。

    Returns:
        有效开关与审计标签。
    """
    args = tool_args if isinstance(tool_args, dict) else {}
    raw_auto = bool(args.get("_auto_approve"))
    raw_rev = _truthy(args.get("_approval_reviewer"))
    env_rev = _reviewer_env_on()
    p = (profile if profile is not None else _runtime_profile()) or ""
    p = str(p).strip().lower()

    if p in ("production", "prod", "staging", "stage", "preprod"):
        client_flags = raw_auto or raw_rev
        allow_client = env_rev and _tool_args_allowlist_on()
        if client_flags and not allow_client:
            logger.warning(
                "approval_trust: ignored tool_args _auto_approve/_approval_reviewer "
                "profile=%s env_reviewer=%s allow_tool_args=%s",
                p,
                env_rev,
                _tool_args_allowlist_on(),
            )
            return ToolApproveFlags(
                auto_approve=False,
                approval_reviewer=env_rev,
                ignored_client_flags=True,
                source="env_only" if env_rev else "blocked_prod",
            )
        if allow_client:
            return ToolApproveFlags(
                auto_approve=raw_auto,
                approval_reviewer=raw_rev or env_rev,
                ignored_client_flags=False,
                source="allowlist_tool_args",
            )
        return ToolApproveFlags(
            auto_approve=False,
            approval_reviewer=env_rev,
            ignored_client_flags=False,
            source="env_only" if env_rev else "blocked_prod",
        )

    # development / unset：允许，但标记
    if raw_auto or raw_rev:
        return ToolApproveFlags(
            auto_approve=raw_auto,
            approval_reviewer=raw_rev or env_rev,
            ignored_client_flags=False,
            source="dev_auto_approve",
        )
    return ToolApproveFlags(
        auto_approve=False,
        approval_reviewer=env_rev,
        ignored_client_flags=False,
        source="env_only" if env_rev else "none",
    )


def actor_is_trusted_approver(actor_id: Optional[str]) -> bool:
    """判断解析出的 actor_id 是否可作为签批人（非空且非匿名占位）。

    Args:
        actor_id: 身份解析得到的 actor。

    Returns:
        True 表示可写入 approved_by。
    """
    a = str(actor_id or "").strip()
    if not a:
        return False
    return a.lower() not in (
        "anonymous",
        "dev-anonymous",
        "unknown",
        "none",
        "null",
    )


def require_trusted_approver_or_reject(
    *,
    resolved_actor_id: Optional[str],
    body_approved_by: Optional[str] = None,
    profile: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """签批人决议：只用可信身份；忽略 body 默认 admin。

    Args:
        resolved_actor_id: 网关/JWT/API key 解析的 actor。
        body_approved_by: 请求体自称（仅开发且无身份时作最后手段）。
        profile: 可选 profile 覆盖。

    Returns:
        ``(approved_by, error_code)``。error_code 非空则应 HTTP 拒绝。
    """
    p = (profile if profile is not None else _runtime_profile()) or ""
    p = str(p).strip().lower()
    body = str(body_approved_by or "").strip()

    if actor_is_trusted_approver(resolved_actor_id):
        actor = str(resolved_actor_id).strip()
        if body and body != actor:
            logger.warning(
                "approval_trust: ignored body approved_by=%r; using resolved=%r",
                body,
                actor,
            )
        return actor, None

    # 无可信身份
    if p in ("production", "prod", "staging", "stage", "preprod"):
        return None, "approval_actor_required"

    # 开发：仍禁止默认 admin；无 body 则拒
    if body and body.lower() != "admin":
        logger.warning(
            "approval_trust: dev fallback body approved_by=%r without trusted actor",
            body,
        )
        return body, None
    if body.lower() == "admin":
        return None, "approval_actor_spoof_rejected"
    return None, "approval_actor_required"
