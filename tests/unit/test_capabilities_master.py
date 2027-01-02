"""A2 D3/CAP-5：能力主数据 YAML 防脱节。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "capabilities_master.py"


@pytest.fixture(scope="module")
def master_mod():
    """加载 scripts/capabilities_master.py。"""
    spec = importlib.util.spec_from_file_location("capabilities_master", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_capabilities_master_files_exist(master_mod):
    """仓库内须提交 capabilities.yaml 与 join_map 覆盖率。"""
    assert master_mod.DEFAULT_YAML.is_file(), f"missing {master_mod.DEFAULT_YAML}"
    assert master_mod.DEFAULT_JOIN.is_file(), f"missing {master_mod.DEFAULT_JOIN}"


def test_capabilities_master_matches_live(master_mod):
    """
    活抽取须与已提交主数据一致。

    若失败：python3 scripts/capabilities_master.py --write
    """
    result = master_mod.check_capabilities_master()
    assert result["ok"], (
        f"drift expected={result['expected']} actual={result['actual']} "
        f"added={result['added'][:3]} removed={result['removed'][:3]} "
        f"detail={result['detail']}"
    )


def test_build_capabilities_master_shape(master_mod):
    """主数据结构含 schema/capabilities，且声明不进图。"""
    snap = master_mod.build_capabilities_master()
    assert snap["schema_version"] == 1
    assert snap["capability_count"] == len(snap["capabilities"])
    assert snap["capability_count"] > 0
    assert "NOT embedded in graph" in str(snap.get("note") or "")
    kinds = snap["location_kind_counts"]
    assert kinds.get("file_line", 0) > 0
    first = snap["capabilities"][0]
    for key in ("id", "name", "location", "location_kind", "status", "chapter"):
        assert key in first
    # 统计章 / AUTO-STATS 不得进主数据
    assert all(c.get("chapter") != "统计" for c in snap["capabilities"])
    assert all(c.get("name") != "**总计**" for c in snap["capabilities"])
