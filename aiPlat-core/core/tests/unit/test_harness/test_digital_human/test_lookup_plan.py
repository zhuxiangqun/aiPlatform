"""lookup_plan：闭集目录 + LLM 选源解析/护栏。"""
from __future__ import annotations

import pytest

from core.apps.digital_human.service.lookup_plan import (
    bias_plan_for_mechanism,
    catalog_ids,
    default_lookup_plan,
    format_lookup_hint,
    load_source_catalog,
    parse_lookup_plan_response,
    plan_from_source_ids,
    select_lookup_plan,
    validate_sources,
)



def test_catalog_has_no_constitution():
    load_source_catalog(reload=True)
    assert "constitution" not in catalog_ids()
    assert "code_graph" in catalog_ids()
    assert "capability_graph" in catalog_ids()

def test_catalog_loads_closed_set():
    cat = load_source_catalog(reload=True)
    ids = catalog_ids()
    assert "page_dom" in ids
    assert "domain_yaml" in ids
    assert "capabilities" in ids
    assert len(cat) >= 7


def test_validate_sources_drops_illegal_and_dedupes():
    out = validate_sources(
        ["page_dom", "github", "page_dom", "domain_yaml", "not_a_source"]
    )
    assert out == ["page_dom", "domain_yaml"]


def test_empty_after_validate_uses_default():
    p = plan_from_source_ids(["invented_source"], reason="x")
    assert p.fallback is True
    assert p.sources
    assert all(s in catalog_ids() for s in p.sources)


def test_parse_strips_illegal_and_maps_skills():
    p = parse_lookup_plan_response(
        '{"sources":["domain_yaml","page_data","evil"],"reason":"字段题"}'
    )
    assert p.fallback is False
    assert p.sources[0] == "domain_yaml"
    assert "evil" not in p.sources
    assert "query_platform_knowledge" in p.required_skills
    hint = format_lookup_hint(p)
    assert "query_platform_knowledge(force=true)" in hint
    assert "domain_yaml" in hint


def test_parse_page_dom_requires_analyze_page_not_force_qpk():
    p = parse_lookup_plan_response(
        '{"sources":["page_dom","page_data"],"reason":"怎么点"}'
    )
    assert p.required_skills == ["analyze_page"]
    hint = format_lookup_hint(p)
    assert "analyze_page" in hint
    assert "query_platform_knowledge(force=true)" not in hint


def test_parse_failure_conservative_default():
    p = parse_lookup_plan_response("不是 JSON")
    assert p.fallback is True
    assert "page_data" in p.sources
    assert all(s in catalog_ids() for s in p.sources)


@pytest.mark.asyncio
async def test_select_lookup_plan_with_mock_llm():
    async def _fake(_prompt: str):
        return {
            "content": '{"sources":["domain_yaml","page_data"],"reason":"要字段"}'
        }

    plan = await select_lookup_plan(
        "文档里需要什么字段？",
        "当前域: demo；从文档生成",
        llm_generate=_fake,
    )
    assert plan.sources[0] == "domain_yaml"
    assert "query_platform_knowledge" in plan.required_skills
    assert format_lookup_hint(plan).startswith("=== Agent 取证提示")


@pytest.mark.asyncio
async def test_select_lookup_plan_llm_error_falls_back():
    async def _boom(_prompt: str):
        raise RuntimeError("no model")

    plan = await select_lookup_plan("随便问", "", llm_generate=_boom)
    assert plan.fallback is True
    assert plan.sources


def test_bias_noop_for_non_mechanism():
    p = plan_from_source_ids(["brief", "page_data"], reason="库存")
    out = bias_plan_for_mechanism(p, "工作区有哪些 Agent")
    assert out.sources == p.sources


@pytest.mark.asyncio
async def test_select_lookup_plan_llm_error_on_mechanism_still_biases():
    async def _boom(_prompt: str):
        raise RuntimeError("no model")

    plan = await select_lookup_plan(
        "建议业务域怎么算",
        "",
        llm_generate=_boom,
    )
    assert plan.sources[:2] == ["code_graph", "capability_graph"]
    assert "query_platform_knowledge" in plan.required_skills
