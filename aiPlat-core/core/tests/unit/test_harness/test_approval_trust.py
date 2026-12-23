"""P0-G G2：approval_trust 可信签批与 tool_args 自持。"""
from __future__ import annotations

import pytest

from core.harness.infrastructure.gates.approval_trust import (
    require_trusted_approver_or_reject,
    resolve_tool_approve_flags,
)


@pytest.fixture(autouse=True)
def _clear_profile_env(monkeypatch):
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)
    monkeypatch.delenv("AIPLAT_ENV", raising=False)
    monkeypatch.delenv("AIPLAT_APPROVAL_REVIEWER", raising=False)
    monkeypatch.delenv("AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS", raising=False)


def test_prod_ignores_tool_args_auto_approve(monkeypatch):
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    flags = resolve_tool_approve_flags(
        {"_auto_approve": True, "_approval_reviewer": "1"}
    )
    assert flags.auto_approve is False
    assert flags.approval_reviewer is False
    assert flags.ignored_client_flags is True
    assert flags.source == "blocked_prod"


def test_prod_env_reviewer_without_tool_args(monkeypatch):
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_APPROVAL_REVIEWER", "1")
    flags = resolve_tool_approve_flags({"_auto_approve": True})
    assert flags.auto_approve is False
    assert flags.approval_reviewer is True
    assert flags.ignored_client_flags is True
    assert flags.source == "env_only"


def test_prod_allowlist_honors_tool_args(monkeypatch):
    monkeypatch.setenv("AIPLAT_PROFILE", "staging")
    monkeypatch.setenv("AIPLAT_APPROVAL_REVIEWER", "1")
    monkeypatch.setenv("AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS", "1")
    flags = resolve_tool_approve_flags(
        {"_auto_approve": True, "_approval_reviewer": "1"}
    )
    assert flags.auto_approve is True
    assert flags.approval_reviewer is True
    assert flags.ignored_client_flags is False
    assert flags.source == "allowlist_tool_args"


def test_dev_allows_tool_args(monkeypatch):
    monkeypatch.setenv("AIPLAT_PROFILE", "development")
    flags = resolve_tool_approve_flags({"_auto_approve": True})
    assert flags.auto_approve is True
    assert flags.source == "dev_auto_approve"


def test_reject_body_admin_without_identity_prod():
    who, err = require_trusted_approver_or_reject(
        resolved_actor_id=None,
        body_approved_by="admin",
        profile="production",
    )
    assert who is None
    assert err == "approval_actor_required"


def test_reject_body_admin_spoof_in_dev():
    who, err = require_trusted_approver_or_reject(
        resolved_actor_id="anonymous",
        body_approved_by="admin",
        profile="development",
    )
    assert who is None
    assert err == "approval_actor_spoof_rejected"


def test_trusted_actor_wins_over_body():
    who, err = require_trusted_approver_or_reject(
        resolved_actor_id="alice@corp",
        body_approved_by="admin",
        profile="production",
    )
    assert err is None
    assert who == "alice@corp"
