"""XiaozhuSubjectAdapter — 答法金标 Subject 注册与 roundtrip。"""
from __future__ import annotations

from core.apps.eval.service.subject_adapter import (
    XIAOZHU_V1_CAPS,
    get_subject_adapter,
    list_subject_kinds,
)


def test_xiaozhu_registered():
    """xiaozhu 已进 Subject 注册表。"""
    kinds = list_subject_kinds()
    assert "xiaozhu" in kinds
    assert "code_review" in kinds


def test_xiaozhu_catalog_and_guides_roundtrip():
    """guides 定稿题：validate → execute → judge → normalize。

    为什么：词义类（智能澄清）已 expect_none；本 UT 用仍凭 pageData 定稿的去向题。
    """
    adapter = get_subject_adapter("xiaozhu")
    ids = {r["capability_id"] for r in adapter.capability_catalog()}
    assert ids == set(XIAOZHU_V1_CAPS)
    case = {
        "case_id": "xiaozhu.task_completion.where_to_go_ut",
        "capabilities": ["task_completion"],
        "mode": "guides",
        "question": (
            "这个画面有四个去向：打开交付计划、业务说明书、继续问题重构、去下一步。"
            "我到底应该去哪里为好？"
        ),
        "page_data": "本屏首选去向: 首选：点「去下一步」进入「选业务域」。打开交付计划只是回看。",
        "expect_contains": ["去下一步", "选业务域"],
        "forbid_contains": ["先核口径"],
    }
    assert adapter.validate_case(case) == []
    result = adapter.execute(case)
    judgment = adapter.judge(case, result)
    normalized = adapter.normalize(case, result, judgment)
    assert judgment["passed"] is True, judgment
    assert normalized["claim_eligible"] is False


def test_xiaozhu_rejects_unknown_cap():
    """超出 v1 caps 的能力被拒。"""
    adapter = get_subject_adapter("xiaozhu")
    errs = adapter.validate_case(
        {
            "case_id": "x",
            "capabilities": ["long_context"],
            "question": "q",
        }
    )
    assert any(e.startswith("xiaozhu_cap_out_of_scope:") for e in errs)


def test_xiaozhu_v1_includes_robustness_and_memory():
    """A 扩面后 catalog 含 robustness / multi_turn_memory。"""
    assert "robustness" in XIAOZHU_V1_CAPS
    assert "multi_turn_memory" in XIAOZHU_V1_CAPS


def test_xiaozhu_live_holdout_smoke(monkeypatch):
    """薄 B：live=True 走 generate_answer；claim 仍 false。"""
    import asyncio

    async def fake_gen(text, **kwargs):
        return "你在「告警中心」。路由：/alerts", b"", {}

    monkeypatch.setattr(
        "core.apps.digital_human.service.voice_pipeline.generate_answer",
        fake_gen,
    )
    adapter = get_subject_adapter("xiaozhu")
    out = adapter.execute(
        {
            "case_id": "x",
            "question": "我现在在哪个画面？",
            "page_data": "路由: /alerts；页名: 告警中心；本页目的: 告警",
            "live_assert": {
                "require_any_substrings": ["告警中心"],
                "forbid_substrings": ["按现有证据我答不到"],
                "forbid_clarify_meta": True,
            },
        },
        env={"live": True},
    )
    assert out.get("runtime_tier") == "live"
    assert out.get("runtime_claim") is False
    assert out.get("ok") is True
    judgment = adapter.judge({}, out)
    assert judgment["passed"] is True
    # silence unused
    assert asyncio is not None
