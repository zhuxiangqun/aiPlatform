"""consult_turn_plan：一轮理解契约解析与投影（含 QuestionFrame）。"""
from __future__ import annotations

import json

import pytest

from core.apps.digital_human.service.answer_chain import format_ask_for_prompt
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


def test_parse_turn_plan_menu_nav_forces_brief():
    raw = json.dumps(
        {
            "action": "proceed",
            "ask_type": "howto",
            "need_screen": True,
            "sources": ["page_dom", "page_data"],
            "reason": "wrong local howto",
        },
        ensure_ascii=False,
    )
    plan = parse_turn_plan_response(
        raw,
        question="在哪里创建团队？",
        page_data="团队配置 Agent 研发团队（默认）",
    )
    assert plan.need_screen is False
    assert plan.sources[0] == "brief"
    assert "brief" in plan.sources


@pytest.mark.asyncio
async def test_decide_menu_nav_short_circuits_to_brief():
    async def must_not_call(_prompt):
        raise AssertionError("menu nav must not call turn-plan LLM")

    plan = await decide_consult_turn_plan(
        "在哪里创建团队？",
        dialogue="",
        page_data="工厂状态一行: 项目3",
        page_summary="路由: /app/factory；页名: 应用工厂",
        llm_generate=must_not_call,
    )
    assert plan.reason == "menu_navigation_brief"
    assert plan.need_screen is False
    assert plan.sources[0] == "brief"


def test_parse_turn_plan_ask_requires_question():
    raw = json.dumps({"action": "ask", "ask_type": "other", "sources": ["page_data"]})
    plan = parse_turn_plan_response(raw, question="这个", page_data="")
    # 无 question → 规则降级 proceed
    assert plan.action == "proceed"
    assert plan.fallback is True


def test_parse_turn_plan_question_frame_keeps_allowed_focus():
    """evidence_focus 只能勾选短摘里已有标签；非法标签丢弃。"""
    page = (
        "工厂状态一行: 项目3|跑中0|完成1|暂停2；"
        "当前 hop 实况: 尚无 hop 样本；"
        "应用工厂下一步: 人审暂停：先审批通过；"
        "当前卡住原因: 继续有效 hop 至 N≥20"
    )
    raw = json.dumps(
        {
            "action": "proceed",
            "ask_type": "status",
            "need_screen": True,
            "sources": ["page_data", "page_dom"],
            "interpreted_ask": "询问智能视频应用当前做到哪一阶段",
            "evidence_focus": [
                "应用工厂下一步",
                "工厂状态一行",
                "伪造字段不应保留",
            ],
            "reason": "进度题",
        },
        ensure_ascii=False,
    )
    plan = parse_turn_plan_response(
        raw,
        question="智能视频内容理解工具做到哪了？",
        page_data=page,
        page_summary=page,
    )
    assert plan.interpreted_ask.startswith("询问智能视频")
    assert "应用工厂下一步" in plan.evidence_focus
    assert "工厂状态一行" in plan.evidence_focus
    assert "伪造字段不应保留" not in plan.evidence_focus

    spec = turn_plan_to_ask_spec(plan, "智能视频内容理解工具做到哪了？")
    assert spec.interpreted_ask.startswith("询问智能视频")
    assert "应用工厂下一步" in spec.evidence_focus
    block = format_ask_for_prompt(spec)
    assert "理解复述" in block
    assert "应用工厂下一步" in block
    assert "作答目标" not in block


def test_parse_turn_plan_drops_invented_focus_when_no_page():
    raw = json.dumps(
        {
            "action": "proceed",
            "ask_type": "status",
            "sources": ["page_data"],
            "interpreted_ask": "问进度",
            "evidence_focus": ["应用工厂下一步"],
        },
        ensure_ascii=False,
    )
    plan = parse_turn_plan_response(raw, question="做到哪了", page_data="", page_summary="")
    assert plan.evidence_focus == []
    assert plan.interpreted_ask == "问进度"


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
                    "interpreted_ask": "询问应用完成进度",
                    "evidence_focus": ["应用工厂下一步"],
                    "reason": "mock",
                },
                ensure_ascii=False,
            )
        }

    plan = await decide_consult_turn_plan(
        "这个应用做到什么程度啦",
        page_data="应用工厂下一步: 点开始构建；projectCount: 3",
        llm_generate=_fake,
    )
    assert plan.action == "proceed"
    assert plan.ask_type == "status"
    assert plan.need_screen is True
    assert "询问应用完成进度" in plan.interpreted_ask
    assert "应用工厂下一步" in plan.evidence_focus
