"""Self-test for scripts/check_dual_capability_register.py (NORM-DOC-001 / G5)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_dual_capability_register.py"


@pytest.fixture(scope="module")
def mod():
    """加载 check_dual_capability_register 模块。"""
    spec = importlib.util.spec_from_file_location(
        "check_dual_capability_register", SCRIPT
    )
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def test_registry_without_caps_fails(mod, monkeypatch):
    """只改 registry 不改 CAPS → ERROR。"""
    monkeypatch.setattr(
        mod,
        "_diff_names",
        lambda _base: {"aiPlat-core/core/capability_registry.yaml"},
    )
    monkeypatch.setattr(
        mod.subprocess,
        "run",
        lambda *a, **k: type("R", (), {"returncode": 0})(),
    )
    # only stub auto_register path inside check — patch subprocess for auto_register
    calls = {"n": 0}

    def fake_run(argv, **kwargs):
        calls["n"] += 1
        # first call in check is not subprocess for diff (patched); this is auto_register
        return type("R", (), {"returncode": 0})()

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    assert mod.check(base="HEAD") == 1


def test_both_sides_ok(mod, monkeypatch):
    """CAPS + registry 同批 → OK（auto_register 绿）。"""
    monkeypatch.setattr(
        mod,
        "_diff_names",
        lambda _base: {
            "AIPLAT_CAPABILITIES.md",
            "aiPlat-core/core/capability_registry.yaml",
        },
    )
    monkeypatch.setattr(
        mod.subprocess,
        "run",
        lambda *a, **k: type("R", (), {"returncode": 0})(),
    )
    assert mod.check(base="HEAD") == 0
