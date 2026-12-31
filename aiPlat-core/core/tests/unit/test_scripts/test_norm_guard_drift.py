"""norm↔guard 漂移检查单元测试（P1）。"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SCRIPTS = ROOT / "scripts"


def _load(name: str):
    path = SCRIPTS / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_map_full_cover_and_clean_drift():
    """现网 map 全覆盖且 schema 干净时 collect_warnings 为空。"""
    report = _load("report_norm_guard_p0")
    drift = _load("check_norm_guard_drift")
    rule_ids = set(report.load_rule_ids())
    mapping = report.load_map()
    assert rule_ids, "arch_guard_rules must have rule ids"
    assert rule_ids - set(mapping) == set(), "map must cover all rule ids"
    warns = drift.collect_warnings()
    assert warns == [], warns


def test_model_sample_no_purpose_fork_guard():
    """NORM-MODEL-002 机械门走 purpose ratchet 脚本；不引入 purpose 分叉 arch_guard。"""
    report = _load("report_norm_guard_p0")
    data = report._load_yaml(report.INDEX_PATH)
    norms = {n["id"]: n for n in data.get("norms") or []}
    m2 = norms["NORM-MODEL-002"]
    assert m2["class"] == "process"
    assert m2["enforce"] == "guard"
    assert m2.get("agent_checks")
    guards = m2.get("guards") or []
    assert any("check_purpose_profiles_ratchet.py" in str(g) for g in guards)
    assert not any(str(g).startswith("arch_guard:") for g in guards)
    m1 = norms["NORM-MODEL-001"]
    assert m1["enforce"] == "guard"
    for g in m1["guards"]:
        assert g.startswith("arch_guard:")
        assert "purpose" not in g.lower()
        assert "§" not in g


def test_boundary_inject_nodes_fully_aligned():
    """注入节点均挂有效 NORM-*（pending 已转正）。"""
    from datetime import date

    drift = _load("check_norm_guard_drift")
    nodes = drift.iter_boundary_inject_nodes()
    assert nodes, "boundary_rules should have inject nodes"
    items, warns = drift.collect_inject_rows(today=date(2026, 12, 29))
    assert warns == [], warns
    assert items == [], items
    for entry in nodes:
        nid = str(entry["node"].get("norm_id") or "")
        assert nid.startswith("NORM-"), entry["loc"]
