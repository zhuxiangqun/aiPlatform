"""Self-test for Phase H ci_gate_duration budget in posture report."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "report_quality_guarantee_posture.py"


@pytest.fixture(scope="module")
def mod():
    """加载 report_quality_guarantee_posture 模块。"""
    spec = importlib.util.spec_from_file_location(
        "report_quality_guarantee_posture", SCRIPT
    )
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def test_unset_duration_skips_budget(mod, monkeypatch):
    """未设 duration → check_budget OK。"""
    monkeypatch.delenv("AIPLAT_CI_GATE_DURATION_SECONDS", raising=False)
    assert mod.check_budget(strict=True) == 0


def test_over_budget_warn_then_strict(mod, monkeypatch):
    """超预算：默认 WARNING exit 0；strict 失败。"""
    monkeypatch.setenv("AIPLAT_CI_GATE_DURATION_SECONDS", "99999")
    monkeypatch.setenv("AIPLAT_CI_GATE_BUDGET_SECONDS", "1")
    monkeypatch.delenv("AIPLAT_CI_GATE_DURATION_STRICT", raising=False)
    assert mod.check_budget(strict=False) == 0
    assert mod.check_budget(strict=True) == 1
