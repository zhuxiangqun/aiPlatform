"""P0-G：审批豁免台账 normalize / 到期 / 匹配。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core.harness.infrastructure.gates.approval_exemption import (
    ExemptionLedger,
    _reset_exemption_ledger_for_tests,
    find_active_exemption,
    normalize_exemption,
)


@pytest.fixture(autouse=True)
def _reset():
    _reset_exemption_ledger_for_tests()
    yield
    _reset_exemption_ledger_for_tests()


def test_normalize_rejects_admin_approver():
    assert (
        normalize_exemption(
            {
                "exemption_id": "e1",
                "tool_pattern": "email",
                "approved_by": "admin",
                "expires_at": "2099-01-01T00:00:00+00:00",
            }
        )
        is None
    )


def test_expired_not_active(tmp_path: Path):
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    future = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    yaml_text = f"""
exemptions:
  - exemption_id: dead
    tool_pattern: email
    approved_by: alice@corp
    expires_at: "{past}"
  - exemption_id: live
    tool_pattern: email
    approved_by: alice@corp
    expires_at: "{future}"
"""
    p = tmp_path / "exemptions.yaml"
    p.write_text(yaml_text, encoding="utf-8")
    led = ExemptionLedger(path=p)
    assert led.reload() == 2
    hit = led.lookup("email")
    assert hit is not None
    assert hit.exemption_id == "live"


def test_find_active_respects_actor_scope():
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    ex = normalize_exemption(
        {
            "exemption_id": "a1",
            "tool_pattern": "slack",
            "approved_by": "bob@corp",
            "expires_at": future,
            "actor_id": "svc-bot",
        }
    )
    assert ex is not None
    assert (
        find_active_exemption([ex], tool_name="slack", actor_id="other") is None
    )
    assert (
        find_active_exemption([ex], tool_name="slack", actor_id="svc-bot") is not None
    )


def test_upsert_and_revoke_persist(tmp_path: Path, monkeypatch):
    from core.harness.infrastructure.gates.approval_exemption import (
        ExemptionLedger,
        list_exemptions,
        revoke_exemption,
        upsert_exemption,
    )

    p = tmp_path / "exemptions.yaml"
    monkeypatch.setenv("AIPLAT_APPROVAL_EXEMPTIONS_PATH", str(p))
    future = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    ex, err = upsert_exemption(
        {
            "exemption_id": "http-1",
            "tool_pattern": "email",
            "expires_at": future,
            "rationale": "ops window",
        },
        path=p,
        approved_by="alice@corp",
    )
    assert err is None and ex is not None
    assert ex.approved_by == "alice@corp"
    listed = list_exemptions(path=p, active_only=True)
    assert len(listed) == 1
    assert listed[0].exemption_id == "http-1"

    revoked, rerr = revoke_exemption("http-1", path=p, revoked_by="alice@corp")
    assert rerr is None and revoked is not None and revoked.revoked is True
    assert list_exemptions(path=p, active_only=True) == []

    led = ExemptionLedger(path=p)
    assert led.reload() == 1
    assert led.lookup("email") is None
