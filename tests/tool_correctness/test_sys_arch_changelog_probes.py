"""Self-test for scripts/check_sys_arch_changelog_probes (Phase D+ / D2)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_sys_arch_changelog_probes.py"


@pytest.fixture(scope="module")
def mod():
    """加载 check_sys_arch_changelog_probes 模块。"""
    spec = importlib.util.spec_from_file_location(
        "check_sys_arch_changelog_probes", SCRIPT
    )
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def test_live_sys_arch_probes_pass(mod):
    """仓内现状：默认与 STRICT 均应绿（已归档 + probes 补齐）。"""
    assert mod.check(strict=False) == 0
    assert mod.check(strict=True) == 0


def test_sensitive_without_probes_fails_strict(mod, tmp_path, monkeypatch):
    """敏感声明缺 probes: → STRICT 失败、默认 WARNING exit 0。"""
    fake = tmp_path / "system-architecture-contract.md"
    fake.write_text(
        "# t\n\n"
        "> 2099-01-01：改鉴权透传。**不改变** `run_id`/`trace_id`/`request_id` "
        "或鉴权透传语义。`clause-sync`\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(mod, "SYS_ARCH", fake)
    monkeypatch.setattr(mod, "ARCHIVE", tmp_path / "archive.md")
    assert mod.check(strict=True) == 1
    assert mod.check(strict=False) == 0
