"""Self-test for scripts/check_skip_claude_md_allowlist.py (NORM-INJECT-001)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_skip_claude_md_allowlist.py"


@pytest.fixture(scope="module")
def sk():
    """加载 check_skip_claude_md_allowlist 模块。"""
    spec = importlib.util.spec_from_file_location("check_skip_claude_md_allowlist", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scan_dict_literal(sk, tmp_path):
    """Dict 字面量 skip_claude_md=True 应被扫到。"""
    f = tmp_path / "x.py"
    f.write_text(
        'def f():\n    return {"skip_claude_md": True, "purpose": "clarify"}\n',
        encoding="utf-8",
    )
    assert sk.scan_file(f) == [2]


def test_extra_file_warns(sk, monkeypatch):
    """未登记文件默认 WARNING（exit 0）；strict → 1。"""
    monkeypatch.setattr(
        sk,
        "collect_sites",
        lambda: {"aiPlat-core/core/harness/evil.py": [10]},
    )
    monkeypatch.setattr(sk, "load_allowlist", lambda: {"files": []})
    assert sk.check() == 0
    assert sk.check(strict=True) == 1


def test_allowlisted_ok(sk, monkeypatch):
    """登记文件通过。"""
    monkeypatch.setattr(
        sk,
        "collect_sites",
        lambda: {"aiPlat-core/core/apps/fde/service/clarify_dialog.py": [1]},
    )
    monkeypatch.setattr(
        sk,
        "load_allowlist",
        lambda: {
            "files": [
                {
                    "path": "aiPlat-core/core/apps/fde/service/clarify_dialog.py",
                    "reason": "clarify",
                }
            ]
        },
    )
    assert sk.check(strict=True) == 0


def test_live_allowlist_covers_scan(sk):
    """仓内扫描相对当前 allowlist 无 EXTRA（B+ WARNING 基线干净）。"""
    assert sk.check(strict=True) == 0
