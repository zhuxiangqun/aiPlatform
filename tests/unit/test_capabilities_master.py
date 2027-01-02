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


def test_join_map_v3_route_cap_graph_and_deploy_unit(master_mod):
    """join_map v3：route + cap_graph_node + deploy_unit 均有命中。"""
    master = master_mod.build_capabilities_master()
    join = master_mod.build_join_map_coverage(master)
    assert join["join_map_version"] == 3
    assert join["with_route_line_match"] > 0
    assert join["api_route_files_indexed"] > 0
    assert join["with_cap_graph_node_match"] > 0
    assert join["cap_graph_nodes_indexed"] > 0
    assert join["with_deploy_unit_match"] > 0
    assert join["deploy_unit_path_rules"] > 0
    assert any(e.get("route") for e in join["entries_sample"])
    assert any(e.get("cap_graph_node") for e in join["entries_sample"])
    assert any(e.get("deploy_unit") for e in join["entries_sample"])
    for e in join["entries_sample"]:
        if e.get("route"):
            assert isinstance(e["route"], list)
            assert "method" in e["route"][0] and "path" in e["route"][0]
            break
    for e in join["entries_sample"]:
        if e.get("cap_graph_node"):
            assert isinstance(e["cap_graph_node"], list)
            assert "id" in e["cap_graph_node"][0] and "type" in e["cap_graph_node"][0]
            break
    for e in join["entries_sample"]:
        if e.get("deploy_unit"):
            assert isinstance(e["deploy_unit"], dict)
            assert e["deploy_unit"].get("service") and e["deploy_unit"].get("path")
            break
