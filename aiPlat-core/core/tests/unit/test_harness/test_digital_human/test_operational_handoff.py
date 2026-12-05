"""Digital-human operational intent → governed handoff ACTION."""

from __future__ import annotations

from core.apps.digital_human.service.operational_handoff import (
    append_handoff_action,
    classify_operational_handoff,
)


def test_chat_question_no_handoff():
    assert classify_operational_handoff("四层架构各自干什么？") is None


def test_factory_build_handoff():
    info = classify_operational_handoff("帮忙启动流水线创建项目")
    assert info is not None
    assert info["route"] == "/app/factory"


def test_approve_handoff_governance():
    info = classify_operational_handoff("帮我审批一下待审批单")
    assert info is not None
    assert info["route"] == "/governance"


def test_append_idempotent_and_strips_navigate():
    q = "请帮我部署上线"
    out = append_handoff_action("结论：到工厂确认。\n[ACTION:navigate:/app/factory]", q)
    assert "[ACTION:handoff:/app/factory]" in out
    assert "[ACTION:navigate:" not in out
    out2 = append_handoff_action(out, q)
    assert out2.count("[ACTION:handoff:") == 1


def test_pasted_requirements_with_deploy_phrase_not_handoff():
    """需求正文含「部署分期」+ 追问「这些就是计划吗」不得跳工厂部署。"""
    q = (
        "一期不可宣称…\n"
        "5 路并发是否纳入一期验收属部署分期问题（C-1/C-2）\n"
        "授权 100% 仅按进入授权环节的场次分母口径宣称\n"
        "这些就是计划吗？"
    )
    assert classify_operational_handoff(q) is None
    out = append_handoff_action("不是。这些是验收口径，不是交付计划本身。", q)
    assert "[ACTION:handoff:" not in out
    assert "应用工厂 · 部署" not in out


def test_bare_deploy_substring_not_enough():
    assert classify_operational_handoff("部署分期是什么意思") is None
    assert classify_operational_handoff("请帮我部署上线") is not None
