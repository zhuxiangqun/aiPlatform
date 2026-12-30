"""Self-test for scripts/check_policy_single_check.py (NORM-POLICY-001)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_policy_single_check.py"


@pytest.fixture(scope="module")
def pol():
    """加载 check_policy_single_check 模块。"""
    spec = importlib.util.spec_from_file_location("check_policy_single_check", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scan_rbac_call(pol, tmp_path):
    """rbac_check_permission 调用应命中。"""
    f = tmp_path / "x.py"
    f.write_text(
        "dec = rbac_check_permission(actor_role=r, action='a', resource_type='t')\n",
        encoding="utf-8",
    )
    hits = pol.scan_file(f)
    assert any(k == "rbac_check_permission" for _, k in hits)


def test_def_ignored(pol, tmp_path):
    """def check_permission 不计入。"""
    f = tmp_path / "d.py"
    f.write_text("def check_permission(self, x):\n    return True\n", encoding="utf-8")
    assert pol.scan_file(f) == []


def test_extra_warns(pol, monkeypatch):
    """未登记默认 WARNING；strict → 1。"""
    monkeypatch.setattr(
        pol,
        "collect_sites",
        lambda: {"aiPlat-core/core/api/routers/evil.py": [(1, "rbac_check_permission")]},
    )
    monkeypatch.setattr(pol, "load_allowlist", lambda: {"files": []})
    assert pol.check() == 0
    assert pol.check(strict=True) == 1


def test_live_allowlist_covers(pol):
    """仓内扫描相对 allowlist 无 EXTRA。"""
    assert pol.check(strict=True) == 0
