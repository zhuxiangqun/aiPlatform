"""Self-test for scripts/check_break_glass.py (修正 #5)."""

from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_break_glass.py"


@pytest.fixture(scope="module")
def bg():
    """加载 check_break_glass 模块。"""
    spec = importlib.util.spec_from_file_location("check_break_glass", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _valid(now: datetime, *, expired: bool = False, follow: bool = False) -> dict:
    exp = now + timedelta(hours=12)
    if expired:
        exp = now - timedelta(hours=1)
    d = {
        "schema": "aiplat.break_glass.v1",
        "reason": "unblock contracts-guard flake for one merge",
        "owner": "tester",
        "expires_on": exp.isoformat(),
        "gates": ["arch_guard:§99o"],
    }
    if follow:
        d["follow_up_pr"] = 1234
    return d


def test_validate_ok(bg):
    now = datetime.now(timezone.utc)
    assert bg.validate_entry(Path("x.yaml"), _valid(now), now=now) == []


def test_expired_without_follow_up(bg):
    now = datetime.now(timezone.utc)
    errs = bg.validate_entry(Path("x.yaml"), _valid(now, expired=True), now=now)
    assert any("expired" in e for e in errs)


def test_expired_with_follow_up_ok(bg):
    now = datetime.now(timezone.utc)
    errs = bg.validate_entry(
        Path("x.yaml"), _valid(now, expired=True, follow=True), now=now
    )
    assert not any("expired" in e for e in errs)


def test_short_reason_and_empty_gates(bg):
    now = datetime.now(timezone.utc)
    data = _valid(now)
    data["reason"] = "too short"
    data["gates"] = []
    errs = bg.validate_entry(Path("x.yaml"), data, now=now)
    assert any("reason" in e for e in errs)
    assert any("gates" in e for e in errs)


def test_live_empty_dir_ok(bg):
    """仓内无豁免文件时 check() 为 0。"""
    assert bg.check() == 0
