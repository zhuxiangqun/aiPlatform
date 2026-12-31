"""Self-test for scripts/check_platform_corefacade.py (NORM-API-001)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_platform_corefacade.py"


@pytest.fixture(scope="module")
def pf():
    """加载 check_platform_corefacade 模块。"""
    spec = importlib.util.spec_from_file_location("check_platform_corefacade", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scan_harness_import(pf, tmp_path):
    """直导 core.harness 应命中。"""
    f = tmp_path / "bad.py"
    f.write_text("from core.harness.execution import PipelineEngine\n", encoding="utf-8")
    hits = pf.scan_file(f)
    assert any(k == "harness_import" for _, k, _ in hits)


def test_scan_pipeline_engine(pf, tmp_path):
    """PipelineEngine( 应命中。"""
    f = tmp_path / "eng.py"
    f.write_text("eng = PipelineEngine(cfg)\n", encoding="utf-8")
    hits = pf.scan_file(f)
    assert any(k == "pipeline_engine" for _, k, _ in hits)


def test_comment_ignored(pf, tmp_path):
    """注释行不计入。"""
    f = tmp_path / "ok.py"
    f.write_text("# from core.harness.foo import bar\n", encoding="utf-8")
    assert pf.scan_file(f) == []


def test_live_platform_clean(pf):
    """仓内 platform 生产树应 0 违规（与 arch_guard 对齐）。"""
    assert pf.check() == 0
