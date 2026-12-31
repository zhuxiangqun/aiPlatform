"""Self-test for scripts/check_hitl_l1_reason_codes.py (NORM-HITL-001)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_hitl_l1_reason_codes.py"


@pytest.fixture(scope="module")
def hl():
    """加载 check_hitl_l1_reason_codes 模块。"""
    spec = importlib.util.spec_from_file_location("check_hitl_l1_reason_codes", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_normalize_drop(hl):
    """动态 http_/api_error 前缀归一；其它 f-string 残片丢弃。"""
    assert hl._normalize_drop("http_503") == "http_*"
    assert hl._normalize_drop("http_{e.code}") == "http_*"
    assert hl._normalize_drop("api_error:x") == "api_error:*"
    assert hl._normalize_drop("endpoint_empty") == "endpoint_empty"
    assert hl._normalize_drop("weird_{x}") == ""


def test_extract_frontend_has_unconfigured(hl):
    """FE 精确码含未配置与 endpoint_down。"""
    fe = hl.extract_frontend_exact_codes()
    assert "endpoint_empty" in fe
    assert "endpoint_down" in fe
    assert "ollaya_endpoint_unconfigured" in fe


def test_live_strict(hl):
    """仓内金标 --strict 通过。"""
    assert hl.check(strict=True) == 0


def test_extra_warn(hl, monkeypatch):
    """后端净增默认 WARNING；strict → 1。"""
    monkeypatch.setattr(
        hl,
        "extract_backend_drop_reasons",
        lambda: {"endpoint_empty", "brand_new_drop"},
    )
    monkeypatch.setattr(
        hl,
        "extract_frontend_exact_codes",
        lambda: {
            "endpoint_empty",
            "endpoint_down",
            "error",
            "judge_off",
            "ollaya_endpoint_unconfigured",
            "skip_l1",
            "unconfigured",
        },
    )
    assert hl.check() == 0
    assert hl.check(strict=True) == 1
