"""Self-test for scripts/check_reactloop_allowlist.py (NORM-RUNTIME-002)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_reactloop_allowlist.py"


@pytest.fixture(scope="module")
def rl():
    """加载 check_reactloop_allowlist 模块。"""
    spec = importlib.util.spec_from_file_location("check_reactloop_allowlist", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scan_skips_class_def(rl, tmp_path):
    """class ReActLoop 定义不计入实例化。"""
    f = tmp_path / "loop.py"
    f.write_text("class ReActLoop(Base):\n    pass\n", encoding="utf-8")
    assert rl.scan_file(f) == []


def test_scan_call(rl, tmp_path):
    """ReActLoop( 调用应命中。"""
    f = tmp_path / "x.py"
    f.write_text("loop = ReActLoop(config=c)\n", encoding="utf-8")
    assert rl.scan_file(f) == [1]


def test_extra_warns(rl, monkeypatch):
    """未登记 → 默认 WARNING；strict → 1。"""
    monkeypatch.setattr(
        rl, "collect_sites", lambda: {"aiPlat-core/core/evil.py": [1]}
    )
    monkeypatch.setattr(rl, "load_allowlist", lambda: {"files": []})
    assert rl.check() == 0
    assert rl.check(strict=True) == 1


def test_live_clean(rl):
    """仓内扫描相对 allowlist 无 EXTRA。"""
    assert rl.check(strict=True) == 0
