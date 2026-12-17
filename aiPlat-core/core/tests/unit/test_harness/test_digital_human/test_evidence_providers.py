"""evidence_providers：代码注册闭集，无人写 when_to_use YAML。"""
from __future__ import annotations

from core.apps.digital_human.service.evidence_providers import (
    catalog_prompt_lines,
    get_provider,
    list_providers,
    provider_ids,
    refetch_provider,
)


def test_providers_closed_set_no_constitution():
    ids = provider_ids()
    assert "constitution" not in ids
    assert "page_data" in ids
    assert "code_graph" in ids
    assert "capability_graph" in ids
    assert len(list_providers()) >= 7


def test_catalog_prompt_has_no_when_to_use_prose_keys():
    blob = catalog_prompt_lines()
    assert "when_to_use" not in blob
    assert "do_not_use_for" not in blob
    assert "page_dom" in blob
    assert "已接线" in blob or "闭集" in blob


def test_refetch_page_data():
    hit = refetch_provider(
        "page_data",
        page_data="deliveryPlanProgressPct: 42；seeker_id 必填",
    )
    assert hit.get("ok") is True
    assert "42" in str(hit.get("excerpt") or "")


def test_refetch_page_data_strips_map_json_and_uses_chinese_labels():
    page = (
        '页面地图JSON:{"route":"/diagnostics/fde","buttons":[{"label":"继续：③"}]}\n'
        "hasDiagnosis: false；focusOpenStepTitles: 诊断报告；"
        "deliveryPlanProgressPct: 42"
    )
    hit = refetch_provider("page_data", page_data=page)
    ex = str(hit.get("excerpt") or "")
    assert hit.get("ok") is True
    assert "页面地图JSON" not in ex
    assert '{"route"' not in ex
    assert "已跑问题重构" in ex or "否" in ex
    assert "42" in ex


def test_refetch_page_dom_uses_structured_page_map():
    """生产 pageData 不再塞地图 JSON 时，page_dom 仍须吃 context.dom。"""
    hit = refetch_provider(
        "page_dom",
        page_data="路由: /diagnostics/fde；进度: 12",
        page_map={
            "route": "/diagnostics/fde",
            "headings": ["应用工厂"],
            "buttons": [{"label": "审批"}, {"label": "部署"}],
            "fields": [{"label": "现有技术栈 (选填)", "value": "Java"}],
            "tabs": [],
            "dialogs": [],
        },
        question="审批怎么点",
    )
    ex = str(hit.get("excerpt") or "")
    assert hit.get("ok") is True
    assert "审批" in ex
    assert "现有技术栈" in ex
    assert "Java" in ex


def test_refetch_illegal_source():
    hit = refetch_provider("not_registered")
    assert hit.get("ok") is False
    assert hit.get("note") == "illegal_source"


def test_get_provider_skill():
    p = get_provider("page_dom")
    assert p is not None
    assert p.skill == "analyze_page"
    assert p.kind == "dom"
