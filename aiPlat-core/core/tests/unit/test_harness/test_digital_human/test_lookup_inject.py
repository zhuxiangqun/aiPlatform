"""lookup → 灌证：sources 决定 brief/库存/page，非问法关键词主路径。"""
from __future__ import annotations

from core.apps.digital_human.service.lookup_plan import resolve_consult_injection
from core.apps.digital_human.service.platform_status_brief import (
    build_platform_status_brief,
)


def test_page_sources_without_brief_skip_inventory_block():
    inj = resolve_consult_injection(
        "对于诊断报告里的问题我应该如何解决？",
        "痛点: 选人标准；existing_tech_stack: 本地语音",
        sources=["page_data", "page_dom"],
        lookup_fallback=False,
    )
    assert inj["inject_page"] is True
    assert inj["inject_brief"] is False
    assert inj["include_inventory"] is False


def test_brief_without_inventory_question_is_slim():
    inj = resolve_consult_injection(
        "对于诊断报告里的问题我应该如何解决？",
        "痛点: 选人标准",
        sources=["page_data", "brief"],
        lookup_fallback=False,
    )
    assert inj["inject_brief"] is True
    assert inj["include_inventory"] is False
    brief = build_platform_status_brief(
        page_context={"route": "/diagnostics/fde", "label": "评估"},
        page_data="痛点: 选人标准",
        include_inventory=False,
        force_refresh=True,
    )
    assert "当前页" in brief
    assert "经验回写" not in brief
    assert "待审批" not in brief


def test_inventory_question_with_brief_allows_inventory_flag():
    inj = resolve_consult_injection(
        "平台现在有哪些 skill？",
        "",
        sources=["brief"],
        lookup_fallback=False,
    )
    assert inj["inject_brief"] is True
    assert inj["include_inventory"] is True
    assert inj["inject_page"] is False


def test_lookup_fallback_uses_page_only_for_screen_deixis():
    inj = resolve_consult_injection(
        "这个页面怎么操作",
        "guideGlossary: x",
        sources=["page_data", "brief"],
        lookup_fallback=True,
    )
    assert inj["inject_brief"] is True
    assert inj["include_inventory"] is False
    assert inj["page_only_brief"] is True


def test_lookup_fallback_diagnosis_report_stays_page_only():
    inj = resolve_consult_injection(
        "对于诊断报告里的问题我应该如何解决？",
        "diagnosisPendingConfirmSummary: 待确认技术栈",
        sources=["page_data", "brief"],
        lookup_fallback=True,
    )
    assert inj["inject_brief"] is True
    assert inj["include_inventory"] is False
    assert inj["page_only_brief"] is True


def test_menu_nav_forces_full_brief_even_without_brief_source():
    inj = resolve_consult_injection(
        "在哪里创建团队？",
        "工厂状态一行: 项目3|团队配置 Agent 研发团队",
        sources=["page_data", "page_dom"],
        lookup_fallback=False,
    )
    assert inj["inject_brief"] is True
    assert inj["include_inventory"] is True
    assert inj["page_only_brief"] is False


def test_menu_nav_with_brief_source_allows_inventory():
    inj = resolve_consult_injection(
        "管理画面什么地方可以创建团队？",
        "",
        sources=["brief", "page_data"],
        lookup_fallback=False,
    )
    assert inj["inject_brief"] is True
    assert inj["include_inventory"] is True
    assert inj["page_only_brief"] is False
