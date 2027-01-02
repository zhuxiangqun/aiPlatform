"""A2 D4：eval-cases 离线快照防脱节。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "eval_cases_snapshot.py"


@pytest.fixture(scope="module")
def snap_mod():
    """加载 scripts/eval_cases_snapshot.py。"""
    spec = importlib.util.spec_from_file_location("eval_cases_snapshot", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_eval_cases_snapshot_file_exists(snap_mod):
    """仓库内须提交 eval-cases.snapshot.json。"""
    assert snap_mod.DEFAULT_SNAPSHOT.is_file(), f"missing {snap_mod.DEFAULT_SNAPSHOT}"


def test_eval_cases_snapshot_matches_live(snap_mod):
    """
    活骨架须与已提交快照一致。

    若失败：python3 scripts/eval_cases_snapshot.py --write
    """
    result = snap_mod.check_eval_cases_snapshot()
    assert result["ok"], (
        f"drift expected={result['expected']} actual={result['actual']} "
        f"detail={result['detail']}"
    )


def test_build_eval_cases_snapshot_shape(snap_mod):
    """快照含 packs/path_rules，且路径可匹配 gold/capability pack。"""
    snap = snap_mod.build_eval_cases_snapshot()
    assert snap["schema_version"] == 1
    assert snap["pack_count"] == len(snap["packs"]) > 0
    assert snap["path_rule_count"] == len(snap["path_rules"]) > 0
    assert "NOT embedded in graph" in str(snap.get("note") or "")
    assert snap_mod.match_eval_case_for_path(
        "aiPlat-core/workspace_seeds/eval/code_review_gold/sql_injection_auth.yaml"
    ) == "code_review_gold"
    assert snap_mod.match_eval_case_for_path(
        "aiPlat-core/workspace_seeds/eval/agent_capability/cases/safety.json"
    ) == "agent_capability"
