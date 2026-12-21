"""core_chat：conversational 声明工具/技能时须离开快路径。"""
from __future__ import annotations

from core.api.intents import resolve_core_chat_loop_binding


def test_pure_conversational_stays_fast_path():
    r = resolve_core_chat_loop_binding("conversational", {})
    assert r["create_agent_type"] == "conversational"
    assert r["skills"] == []
    assert r["tools"] == []
    assert r["promoted"] is False


def test_conversational_with_tools_promotes_to_react():
    r = resolve_core_chat_loop_binding(
        "conversational",
        {"required_tools": ["file_operations"], "required_skills": ["app_page_generation"]},
    )
    assert r["create_agent_type"] == "react"
    assert r["promoted"] is True
    assert r["tools"] == ["file_operations"]
    assert r["skills"] == ["app_page_generation"]


def test_conversational_with_skills_only_promotes():
    r = resolve_core_chat_loop_binding(
        "conversational",
        {"required_skills": ["requirement_analysis"]},
    )
    assert r["create_agent_type"] == "react"
    assert r["skills"] == ["requirement_analysis"]
    assert r["promoted"] is True


def test_architecture_profile_react_tools_promotes():
    r = resolve_core_chat_loop_binding(
        "conversational",
        {"architecture_profile": "react_tools"},
    )
    assert r["create_agent_type"] == "react"
    assert r["promoted"] is True


def test_explicit_react_keeps_bindings_without_promoted_flag():
    r = resolve_core_chat_loop_binding(
        "react",
        {"required_tools": ["code"], "required_skills": ["code-hygiene"]},
    )
    assert r["create_agent_type"] == "react"
    assert r["promoted"] is False
    assert r["tools"] == ["code"]
    assert r["skills"] == ["code-hygiene"]
