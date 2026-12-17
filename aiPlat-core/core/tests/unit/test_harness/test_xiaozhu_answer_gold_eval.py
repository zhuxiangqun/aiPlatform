"""小朱答法金标评测包：种子可加载、全绿、禁路径越界。"""
from __future__ import annotations

from pathlib import Path

import pytest

from core.apps.evaluation.xiaozhu_answer_gold import (
    load_gold_cases,
    resolve_gold_dir,
    run_xiaozhu_answer_gold_eval,
    score_case,
    XiaozhuGoldCase,
)

_SEED = (
    Path(__file__).resolve().parents[4]
    / "workspace_seeds"
    / "eval"
    / "xiaozhu_answer_gold"
)


def test_seed_dir_loads_cases():
    """workspace seeds 至少含 guides + verify_gate 题。"""
    cases = load_gold_cases(str(_SEED))
    assert len(cases) >= 10
    modes = {c.mode for c in cases}
    assert "guides" in modes
    assert "verify_gate" in modes


def test_run_seed_gold_all_pass():
    """种子全量应绿（无 LLM）。"""
    out = run_xiaozhu_answer_gold_eval(gold_dir=str(_SEED), persist=False)
    assert out["ok"] is True, [
        (c.get("id"), c.get("reason")) for c in out.get("cases") or [] if not c.get("ok")
    ]
    assert out["pass_count"] == out["case_count"]
    assert out.get("accuracy_claim") is False


def test_score_expect_none():
    """expect_none 题：无定稿算过。"""
    case = XiaozhuGoldCase(
        id="t_none",
        mode="guides",
        question="怎么看诊断报告？",
        page_data="诊断报告在哪看: 卡片展开。",
        expect_none=True,
    )
    row = score_case(case)
    assert row["ok"] is True


def test_resolve_gold_dir_rejects_escape(tmp_path):
    """拒绝跳出 eval / seeds 根。"""
    bad = tmp_path / "outside"
    bad.mkdir()
    with pytest.raises(ValueError):
        resolve_gold_dir(str(bad))
