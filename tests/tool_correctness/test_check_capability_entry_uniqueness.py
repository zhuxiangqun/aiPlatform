"""Self-test for scripts/check_capability_entry_uniqueness.py (NORM-API-001)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_capability_entry_uniqueness.py"


@pytest.fixture(scope="module")
def mod():
    """加载 check_capability_entry_uniqueness 模块。"""
    spec = importlib.util.spec_from_file_location(
        "check_capability_entry_uniqueness", SCRIPT
    )
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_pair_key_sorted(mod):
    """pair key 路径排序稳定。"""
    a = mod.pair_key("foo", "b/x.py", "a/y.py")
    b = mod.pair_key("foo", "a/y.py", "b/x.py")
    assert a == b
    assert a.startswith("foo|a/y.py|")


def test_synthetic_parallel_detected(mod, tmp_path, monkeypatch):
    """合成两文件同名+重叠参数应被检出（夹具证明门可拦）。"""
    # 用内存 defs 表绕过全仓扫描
    defs = {
        "retrieve_kb": [
            (
                "aiPlat-platform/apps/misc/api/a.py",
                ("query", "tenant_id", "limit", "top_k"),
            ),
            (
                "aiPlat-core/core/api/routers/b.py",
                ("query", "tenant_id", "limit", "offset"),
            ),
        ]
    }
    pairs = mod.find_parallel_pairs(defs)
    assert len(pairs) == 1
    assert pairs[0]["name"] == "retrieve_kb"
    assert set(pairs[0]["overlap"]) >= {"query", "tenant_id", "limit"}


def test_facade_excluded_from_live_scan(mod):
    """CoreFacade 路径不计入平行入口（收敛路径）。"""
    for p in mod.find_parallel_pairs():
        assert "/core_facade.py" not in p["path_a"]
        assert "/core_facade.py" not in p["path_b"]
        assert "/facades/" not in p["path_a"]
        assert "/facades/" not in p["path_b"]


def test_live_baseline_clean(mod):
    """仓内相对 baseline 无净增。"""
    assert mod.check(strict=True) == 0
