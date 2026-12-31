"""Self-test for scripts/check_footprint_ladder.py (NORM-COST-001)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_footprint_ladder.py"


@pytest.fixture(scope="module")
def fp():
    """加载 check_footprint_ladder 模块。"""
    spec = importlib.util.spec_from_file_location("check_footprint_ladder", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_import_hint_core(fp):
    """core 路径应映射为 core. 点分 import。"""
    assert fp._import_hint("aiPlat-core/core/harness/foo/bar.py") == "core.harness.foo.bar"


def test_batch_over_max_errors(fp, monkeypatch):
    """>max_zero 个无 caller 新文件 → ERROR。"""
    monkeypatch.setattr(
        fp,
        "list_new_production_py",
        lambda *, base: [
            "aiPlat-core/core/harness/a.py",
            "aiPlat-core/core/harness/b.py",
            "aiPlat-core/core/harness/c.py",
            "aiPlat-core/core/harness/d.py",
        ],
    )
    monkeypatch.setattr(fp, "count_production_callers", lambda _rel: [])
    monkeypatch.setattr(fp, "load_allowlist", lambda: set())
    assert fp.check(base="HEAD", max_zero=3) == 1


def test_one_zero_is_warning_only(fp, monkeypatch):
    """单个无 caller → 默认 WARNING（exit 0）。"""
    monkeypatch.setattr(
        fp,
        "list_new_production_py",
        lambda *, base: ["aiPlat-core/core/harness/lonely.py"],
    )
    monkeypatch.setattr(fp, "count_production_callers", lambda _rel: [])
    monkeypatch.setattr(fp, "load_allowlist", lambda: set())
    assert fp.check(base="HEAD") == 0
    assert fp.check(base="HEAD", strict=True) == 1


def test_wired_file_ok(fp, monkeypatch):
    """有 caller 的新文件通过。"""
    monkeypatch.setattr(
        fp,
        "list_new_production_py",
        lambda *, base: ["aiPlat-core/core/harness/wired.py"],
    )
    monkeypatch.setattr(
        fp, "count_production_callers", lambda _rel: ["aiPlat-core/core/api/x.py"]
    )
    monkeypatch.setattr(fp, "load_allowlist", lambda: set())
    assert fp.check(base="HEAD") == 0
