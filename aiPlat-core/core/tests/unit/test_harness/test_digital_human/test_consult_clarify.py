"""小朱出答前澄清门：解析 JSON、失败 proceed、闸短路。"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from core.apps.digital_human.service.consult_clarify import (
    ClarifyDecision,
    decide_consult_clarify,
    format_clarify_reply,
    parse_clarify_response,
    proceed_decision,
)
from core.apps.digital_human.service import voice_pipeline


@pytest.fixture(autouse=True)
def _ensure_asyncio_loop():
    """integration import creates EventBus Queue — needs a loop on Py3.9."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            raise RuntimeError("closed")
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    yield


def test_parse_ask_and_proceed():
    ask = parse_clarify_response(
        '{"action":"ask","question":"你是问当前页怎么点，还是问域字段？",'
        '"options":["当前页操作","域必填字段","我换个说法"],"reason":"指代不清"}'
    )
    assert ask.action == "ask"
    assert "当前页" in ask.question
    assert len(ask.options) == 3
    text = format_clarify_reply(ask)
    assert text.startswith("请先确认一件事：")
    assert "1. 当前页操作" in text

    assert parse_clarify_response('{"action":"proceed","reason":"已够具体"}').action == "proceed"
    assert parse_clarify_response("not json").action == "proceed"
    assert parse_clarify_response('{"action":"ask"}').action == "proceed"


def test_proceed_decision_helper():
    d = proceed_decision(reason="disabled")
    assert d.action == "proceed"
    assert d.reason == "disabled"


def test_decide_empty_question_asks():
    d = asyncio.run(decide_consult_clarify(""))
    assert d.action == "ask"
    assert d.options


def test_decide_fail_open_on_llm_error(monkeypatch):
    monkeypatch.setenv("AIPLAT_XIAOZHU_CLARIFY", "1")

    async def boom(_prompt):
        raise RuntimeError("down")

    d = asyncio.run(decide_consult_clarify("这个怎么弄", llm_generate=boom))
    assert d.action == "proceed"
    assert "llm_error" in d.reason


def test_decide_inject_llm_ask(monkeypatch):
    monkeypatch.setenv("AIPLAT_XIAOZHU_CLARIFY", "1")

    async def fake(_prompt):
        return SimpleNamespace(
            content='{"action":"ask","question":"你指哪个按钮？","options":["保存","发布"]}'
        )

    d = asyncio.run(decide_consult_clarify("那个呢", llm_generate=fake))
    assert d.action == "ask"
    assert d.question == "你指哪个按钮？"


def test_screen_howto_with_page_skips_clarify(monkeypatch):
    """本页短摘在时，「应该怎么使用这个画面」不得再追问会话里的其它功能。"""
    monkeypatch.setenv("AIPLAT_XIAOZHU_CLARIFY", "1")

    async def must_not_call(_prompt):
        raise AssertionError("clarify LLM must not run for screen howto + page")

    d = asyncio.run(
        decide_consult_clarify(
            "应该怎么使用这个画面？",
            dialogue="你：智能澄清是什么\n小朱：…",
            page_summary="页面: 评测中心\n标题: 评测中心",
            llm_generate=must_not_call,
        )
    )
    assert d.action == "proceed"
    assert d.reason == "screen_orientation_with_page"


def test_is_screen_howto_covers_zenme_shiyong():
    from core.apps.digital_human.service.page_guides import is_screen_howto_question

    assert is_screen_howto_question("应该怎么使用这个画面？")
    assert is_screen_howto_question("这页怎么用")
    assert is_screen_howto_question("这个画面是干什么的？")
    assert is_screen_howto_question("本页有什么用")
    assert not is_screen_howto_question("智能澄清怎么用")
    assert not is_screen_howto_question("Gold match-only 是干什么的")


def test_where_am_i_with_page_skips_clarify(monkeypatch):
    monkeypatch.setenv("AIPLAT_XIAOZHU_CLARIFY", "1")

    async def must_not_call(_prompt):
        raise AssertionError("clarify LLM must not run for where_am_i + page")

    d = asyncio.run(
        decide_consult_clarify(
            "我现在在哪个画面？",
            dialogue="你：智能澄清是什么\n小朱：…",
            page_summary="路由: /eval；页名: 评测中心",
            llm_generate=must_not_call,
        )
    )
    assert d.action == "proceed"
    assert d.reason == "screen_orientation_with_page"


def test_generate_answer_clarify_short_circuit(monkeypatch):
    monkeypatch.setenv("AIPLAT_XIAOZHU_CLARIFY", "1")
    monkeypatch.setenv("AIPLAT_XIAOZHU_TURN_PLAN", "1")
    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")

    from core.apps.digital_human.service.consult_turn_plan import ConsultTurnPlan

    async def fake_turn_plan(question, **_k):
        return ConsultTurnPlan(
            action="ask",
            question="你是问本页操作还是平台概念？",
            options=["本页操作", "平台概念"],
            ask_type="other",
            need_screen=False,
            need_knowledge=False,
            sources=["page_data"],
            reason="test",
        )

    class FakeAgent:
        async def execute(self, _ctx):
            raise AssertionError("must not execute while clarifying")

    class FakeRegistry:
        def get(self, name):
            if name == "platform_consultant":
                return FakeAgent()
            return None

    # 主路径已并入 consult_turn_plan；旧 decide_consult_clarify 不再短接 generate_answer
    monkeypatch.setattr(
        "core.apps.digital_human.service.consult_turn_plan.decide_consult_turn_plan",
        fake_turn_plan,
    )
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(
        "core.apps.digital_human.service.platform_status_brief.build_platform_status_brief",
        lambda **kw: "=== 平台实况简报 ===",
    )

    answer, audio, meta = asyncio.run(voice_pipeline.generate_answer("这个呢"))
    assert "请先确认一件事" in answer
    assert "本页操作" in answer
    assert audio == b""
    assert meta.get("clarify") is True
    assert meta.get("clarify_options") == ["本页操作", "平台概念"]
