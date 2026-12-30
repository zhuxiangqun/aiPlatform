"""Self-test for scripts/check_security_review_fallback.py (C4)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_security_review_fallback.py"


@pytest.fixture(scope="module")
def sr():
    """加载 C4 fallback 模块。"""
    spec = importlib.util.spec_from_file_location(
        "check_security_review_fallback", SCRIPT
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_bot_available_ok(sr, monkeypatch):
    monkeypatch.delenv("AIPLAT_SECURITY_BOT_UNAVAILABLE", raising=False)
    assert sr.check() == 0
    assert sr.check(strict=True) == 0


def test_bot_down_without_label_warns(sr, monkeypatch):
    monkeypatch.setenv("AIPLAT_SECURITY_BOT_UNAVAILABLE", "1")
    monkeypatch.delenv("AIPLAT_SECURITY_REVIEW_LABEL_PRESENT", raising=False)
    assert sr.check() == 0
    assert sr.check(strict=True) == 1


def test_bot_down_with_label_ok(sr, monkeypatch):
    monkeypatch.setenv("AIPLAT_SECURITY_BOT_UNAVAILABLE", "1")
    monkeypatch.setenv("AIPLAT_SECURITY_REVIEW_LABEL_PRESENT", "1")
    assert sr.check(strict=True) == 0
