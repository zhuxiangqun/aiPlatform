"""xiaozhu.capability Case Bank — 配额 / smoke / 定向缺口清单。"""
from __future__ import annotations

from core.apps.eval.service.subject_adapter import XIAOZHU_V1_CAPS
from core.apps.eval.service.xiaozhu_capability_bank import (
    PROFILE_ID_REGRESSION,
    run_xiaozhu_capability_live_smoke,
    run_xiaozhu_capability_smoke,
    validate_xiaozhu_capability_bank,
    xiaozhu_orientation_coverage_draft,
    xiaozhu_regression_status,
)


def test_xiaozhu_capability_bank_validates():
    """种子包经 SubjectAdapter 校验通过。"""
    out = validate_xiaozhu_capability_bank()
    assert out["ok"] is True, out.get("errors")
    assert out["case_count"] >= 20


def test_xiaozhu_regression_quotas_cover_v1_caps():
    """回归盘配额覆盖 XIAOZHU_V1_CAPS 且库存齐。"""
    st = xiaozhu_regression_status()
    assert st["profile_id"] == PROFILE_ID_REGRESSION
    assert set(st["quotas"]) == set(XIAOZHU_V1_CAPS)
    assert st["quota_inventory_ok"] is True
    assert st["gaps"] == []
    assert st["claim_eligible"] is False
    assert st["live_holdout_count"] <= 8


def test_xiaozhu_capability_smoke_fixture_pass():
    """fixture smoke 全过（跳过 live holdout）。"""
    sm = run_xiaozhu_capability_smoke(limit=100)
    assert sm["ok"] is True
    assert sm["passed"] == sm["total"] > 0
    assert sm["claim_eligible"] is False


def test_xiaozhu_capability_live_smoke_mocked(monkeypatch):
    """薄 B live smoke 调 generate_answer；claim 仍 false。"""

    async def fake_gen(text, **kwargs):
        q = text or ""
        # 覆盖 principle_gate 热路径 + 既有 live holdout 的 require_any
        if "热路径" in q:
            return (
                "本屏可见「Run live smoke」：点它。"
                "本屏「Run fixture smoke」是夹具 smoke（无 LLM），绿≠热路径准。",
                b"",
                {},
            )
        if "智能澄清" in q or "诊断助手" in q:
            return "打开「AI 诊断助手」对话补诊断缺口。", b"", {}
        if "这个功能" in q:
            return "近轮指智能澄清：打开对话处理待确认。", b"", {}
        return "你在「告警中心」。路由：/alerts。可点确认。", b"", {}

    monkeypatch.setattr(
        "core.apps.digital_human.service.voice_pipeline.generate_answer",
        fake_gen,
    )
    out = run_xiaozhu_capability_live_smoke(limit=4)
    assert out["total"] >= 1
    assert out["holdout_available"] >= out["total"]
    assert out["runtime_tier"] == "live"
    assert out["claim_eligible"] is False
    assert out["accuracy_claim"] is False
    assert out["passed"] == out["total"]
    assert out["ok"] is True
    # 原则门禁题须优先进默认 limit=4
    first_ids = [r.get("case_id") for r in out.get("rows") or []]
    assert any(
        str(i or "").endswith("eval_hotpath_test_howto") for i in first_ids
    ), first_ids


def test_xiaozhu_live_forbids_capabilities_dump(monkeypatch):
    """live 答若灌 AUTO-STATS / 高级导航 → assert_fail。"""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    async def fake_bad(text, **kwargs):
        return "CAPABILITIES AUTO-STATS\n高级 → 小朱 Regression", b"", {}

    monkeypatch.setattr(
        "core.apps.digital_human.service.voice_pipeline.generate_answer",
        fake_bad,
    )
    adapter = get_subject_adapter("xiaozhu")
    case = {
        "case_id": "xiaozhu.task_completion.eval_hotpath_test_howto",
        "question": "热路径测试怎么做？",
        "page_data": "路由: /eval\n本页目的: 评测中心",
        "live_assert": {
            "forbid_substrings": ["CAPABILITIES AUTO-STATS", "高级 →"],
            "require_any_substrings": ["Run live smoke"],
        },
    }
    result = adapter.execute(case, env={"live": True})
    judgment = adapter.judge(case, result)
    assert judgment["passed"] is False
    errs = " ".join(judgment.get("errors") or [])
    assert "forbid_hit" in errs


def test_xiaozhu_orientation_coverage_draft_lists_slots():
    """PURPOSE×意图槽只列 draft 缺口。"""
    out = xiaozhu_orientation_coverage_draft(
        purposes={"/eval": "评测中心"},
        layer_a_routes=["/eval", "/alerts"],
    )
    assert out["ok"] is True
    assert out["route_count"] == 2
    assert out["draft_count"] == 10
    assert out["claim_eligible"] is False
