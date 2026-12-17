"""consult_turn_plan：一轮理解契约解析与投影。"""
from __future__ import annotations

import json

import pytest

from core.apps.digital_human.service.consult_turn_plan import (
    decide_consult_turn_plan,
    parse_turn_plan_response,
    turn_plan_to_ask_spec,
    turn_plan_to_lookup,
)


def test_parse_turn_plan_screen_next_step():
    raw = json.dumps(
        {
            "action": "proceed",
            "ask_type": "next_step",
            "need_screen": True,
            "need_knowledge": False,
            "sources": ["page_dom", "page_data"],
            "reason": "工厂进度",
        },
        ensure_ascii=False,
    )
    plan = parse_turn_plan_response(
        raw,
        question="下一步应该做什么",
        page_data="应用工厂下一步: 点开始构建",
    )
    assert plan.action == "proceed"
    assert plan.ask_type == "next_step"
    assert plan.need_screen is True
    assert "page_dom" in plan.sources
    spec = turn_plan_to_ask_spec(plan, "下一步应该做什么")
    assert spec.ask_type == "next_step"
    assert spec.need_page_facts is True
    lookup = turn_plan_to_lookup(plan)
    assert "page_data" in lookup.sources or "page_dom" in lookup.sources


def test_parse_turn_plan_ask_requires_question():
    raw = json.dumps({"action": "ask", "ask_type": "other", "sources": ["page_data"]})
    plan = parse_turn_plan_response(raw, question="这个", page_data="")
    # 无 question → 规则降级 proceed
    assert plan.action == "proceed"
    assert plan.fallback is True


@pytest.mark.asyncio
async def test_decide_consult_turn_plan_with_mock_llm():
    async def _fake(_prompt: str):
        return {
            "content": json.dumps(
                {
                    "action": "proceed",
                    "ask_type": "status",
                    "need_screen": True,
                    "need_knowledge": False,
                    "sources": ["page_data", "page_dom"],
                    "reason": "mock",
                },
                ensure_ascii=False,
            )
        }

    plan = await decide_consult_turn_plan(
        "这个应用做到什么程度啦",
        page_data="projectCount: 3",
        llm_generate=_fake,
    )
    assert plan.action == "proceed"
    assert plan.ask_type == "status"
    assert plan.need_screen is True
