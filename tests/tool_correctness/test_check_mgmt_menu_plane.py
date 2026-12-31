"""Self-test for scripts/check_mgmt_menu_plane.py (NORM-MGMT-001)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_mgmt_menu_plane.py"


@pytest.fixture(scope="module")
def mm():
    """加载 check_mgmt_menu_plane 模块。"""
    spec = importlib.util.spec_from_file_location("check_mgmt_menu_plane", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scan_role_menus(mm, tmp_path):
    """识别 ROLE_MENUS / _ROLE_MENU_GROUPS，忽略注释。"""
    p = tmp_path / "x.py"
    p.write_text(
        "# ROLE_MENUS comment\n"
        "ROLE_MENUS = {}\n"
        "_ROLE_MENU_GROUPS = {'a': []}\n",
        encoding="utf-8",
    )
    hits = mm.scan_file(p)
    kinds = {k for _, k in hits}
    assert "ROLE_MENUS" in kinds
    assert "_ROLE_MENU_GROUPS" in kinds


def test_extra_warn_then_strict(mm, monkeypatch):
    """未登记默认 WARNING；strict → 1。"""
    monkeypatch.setattr(
        mm,
        "collect_sites",
        lambda: {"aiPlat-core/core/foo.py": [(1, "ROLE_MENUS")]},
    )
    monkeypatch.setattr(mm, "load_allowlist", lambda: {"files": []})
    assert mm.check() == 0
    assert mm.check(strict=True) == 1


def test_live_allowlist(mm):
    """仓内 --strict 对照 allowlist 通过。"""
    assert mm.check(strict=True) == 0
