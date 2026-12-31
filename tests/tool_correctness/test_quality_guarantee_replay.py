"""Self-test for scripts/check_quality_guarantee_replay (Phase G)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_quality_guarantee_replay.py"


@pytest.fixture(scope="module")
def mod():
    """加载 check_quality_guarantee_replay 模块。"""
    spec = importlib.util.spec_from_file_location(
        "check_quality_guarantee_replay", SCRIPT
    )
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def test_live_replay_pass(mod):
    """仓内现状：默认与 STRICT 均应绿（5/5 + 夹具）。"""
    assert mod.check(strict=False) == 0
    assert mod.check(strict=True) == 0


def test_underfilled_replay_fails_strict(mod, tmp_path, monkeypatch):
    """未满 4/5 → STRICT 失败。"""
    fake = tmp_path / "quality_guarantee_replay_prs.yaml"
    fake.write_text(
        "version: 1\nprs:\n"
        "  - number: 1\n    expect_catch: [purpose]\n"
        "  - number: null\n    expect_catch: [purpose]\n"
        "  - number: null\n    expect_catch: [purpose]\n"
        "  - number: null\n    expect_catch: [purpose]\n"
        "  - number: null\n    expect_catch: [purpose]\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(mod, "REPLAY", fake)
    monkeypatch.setattr(mod, "_catch_ok", lambda _c: True)
    assert mod.check(strict=True) == 1
    assert mod.check(strict=False) == 0
