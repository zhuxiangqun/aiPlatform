"""代码图/能力图现行短摘 — 机制题取证（非 Layer B 抄规则）。"""
from __future__ import annotations

import pytest


def test_search_terms_maps_suggested_domain_alias():
    from core.apps.digital_human.service.system_truth_excerpt import _search_terms

    terms = _search_terms("为什么 MTW-syu 里没有建议业务域？")
    assert "resolveCustomerOntologies" in terms


def test_excerpt_code_graph_hits_resolve_customer_ontologies():
    from core.apps.digital_human.service.system_truth_excerpt import excerpt_code_graph

    hit = excerpt_code_graph("为什么没有建议业务域")
    if not hit.get("ok"):
        # CI 无本地 code_graph.db 时跳过实库断言，仍校验空结果形状
        assert hit.get("notes")
        return
    blob = str(hit.get("excerpt") or "")
    assert "resolveCustomerOntologies" in blob
    assert "代码图现行摘录" in blob
    # 现行逻辑在源码里，不是「已选用就不建议」
    assert "锁安" in blob or "primary_domain" in blob or "lock-service" in blob


def test_query_platform_knowledge_prepends_system_truth_for_mechanism():
    from core.apps.digital_human.service.query_platform_knowledge import (
        query_platform_knowledge,
    )

    pack = query_platform_knowledge(
        "为什么 MTW 没有建议业务域",
        force=True,
        include_system_truth=True,
    )
    excerpt = str(pack.get("excerpt") or "")
    # 有库则应含代码摘录；无库也应 ok 或 notes，且不得假装全库 CRAG
    assert "CRAG" not in excerpt or "非全库" in excerpt or "代码图" in excerpt
    if pack.get("system_truth", {}).get("ok"):
        assert "resolveCustomerOntologies" in excerpt


def test_force_non_mechanism_does_not_skip_wiki_flag(monkeypatch):
    """force=true 的概念题不得因 want_truth 误跳 Wiki。"""
    import core.apps.digital_human.service.consultant_knowledge as ck
    from core.apps.digital_human.service import query_platform_knowledge as qpk

    seen = {}

    def _fake_pack(question, *, page_has_glossary=False, force=False, skip_wiki=False, **_kw):
        seen["skip_wiki"] = skip_wiki
        seen["force"] = force
        seen["called"] = True
        return "按需能力摘录: stub"

    monkeypatch.setattr(ck, "build_on_demand_pack", _fake_pack)
    monkeypatch.setattr(ck, "page_data_has_glossary", lambda *_a, **_k: False)

    qpk.query_platform_knowledge(
        "选模链路是什么",
        force=True,
        include_system_truth=False,
    )
    assert seen.get("force") is True
    assert seen.get("skip_wiki") is False


def test_on_page_howto_skips_concept_pack(monkeypatch):
    """有 pageData 的画面怎么做/热路径：禁再灌概念 pack（即使 force）。"""
    import core.apps.digital_human.service.consultant_knowledge as ck
    from core.apps.digital_human.service import query_platform_knowledge as qpk

    called = {"n": 0}

    def _fake_pack(*_a, **_kw):
        called["n"] += 1
        return "CAPABILITIES AUTO-STATS: should-not-appear"

    monkeypatch.setattr(ck, "build_on_demand_pack", _fake_pack)
    monkeypatch.setattr(ck, "page_data_has_glossary", lambda *_a, **_k: False)
    monkeypatch.setattr(
        "core.apps.digital_human.service.system_truth_excerpt.excerpt_system_truth",
        lambda *_a, **_k: {"ok": False, "excerpt": "", "code": {"notes": ["no_search_terms"]}, "capability": {}},
    )
    page = "路由: /eval\n本页目的: 评测中心\n顶栏按钮: Run match-only"
    out = qpk.query_platform_knowledge(
        "热路径测试怎么做？",
        page_data=page,
        force=True,
        include_system_truth=True,
    )
    assert called["n"] == 0
    assert "skipped_pack_on_page_howto" in (out.get("notes") or [])
    assert "AUTO-STATS" not in (out.get("excerpt") or "")


def test_mechanism_question_sets_skip_wiki(monkeypatch):
    import core.apps.digital_human.service.consultant_knowledge as ck
    from core.apps.digital_human.service import query_platform_knowledge as qpk

    seen = {}

    def _fake_pack(question, *, skip_wiki=False, **_kw):
        seen["skip_wiki"] = skip_wiki
        return ""

    monkeypatch.setattr(ck, "build_on_demand_pack", _fake_pack)
    monkeypatch.setattr(ck, "page_data_has_glossary", lambda *_a, **_k: False)
    monkeypatch.setattr(
        "core.apps.digital_human.service.system_truth_excerpt.excerpt_system_truth",
        lambda *_a, **_k: {"ok": False, "excerpt": "", "code": {}, "capability": {}},
    )

    qpk.query_platform_knowledge("为什么没有建议业务域", include_system_truth=True)
    assert seen.get("skip_wiki") is True


def test_lookup_catalog_wires_code_and_capability_graph():
    from core.apps.digital_human.service.lookup_plan import catalog_by_id, load_source_catalog

    load_source_catalog(reload=True)
    by = catalog_by_id()
    assert by["code_graph"].skill == "query_platform_knowledge"
    assert by["capability_graph"].skill == "query_platform_knowledge"


def test_code_graph_refetch_is_wired():
    from core.apps.digital_human.service.evidence_providers import get_provider

    assert get_provider("code_graph") is not None
    assert get_provider("capability_graph") is not None


def test_is_mechanism_question_narrow_hints():
    from core.apps.digital_human.service.query_platform_knowledge import (
        is_mechanism_question,
    )

    # 口语「为什么」不再当机制（避免 UI 题误判）
    assert not is_mechanism_question("为什么画面上同时显示继续和完成本步")
    assert is_mechanism_question("建议域怎么算的")
    assert is_mechanism_question("建议业务域怎么来的")
    assert not is_mechanism_question("本页下一步是什么")


def test_bias_plan_for_mechanism_noop_keeps_llm_pick():
    from core.apps.digital_human.service.lookup_plan import (
        bias_plan_for_mechanism,
        plan_from_source_ids,
    )

    raw = plan_from_source_ids(
        ["wiki_controlled", "page_data"],
        reason="llm_picked_wiki",
    )
    out = bias_plan_for_mechanism(raw, "建议业务域怎么算")
    assert out.sources == raw.sources


@pytest.mark.asyncio
async def test_select_lookup_plan_respects_llm_without_hard_bias():
    from core.apps.digital_human.service.lookup_plan import select_lookup_plan

    async def _fake(_prompt: str):
        return {
            "content": '{"sources":["wiki_controlled","page_data"],"reason":"手册"}'
        }

    plan = await select_lookup_plan(
        "为什么 MTW 没有建议业务域",
        "",
        llm_generate=_fake,
    )
    assert plan.sources == ["wiki_controlled", "page_data"]


def test_wiki_allows_current_retrieval_filters_design(tmp_path):
    from core.apps.digital_human.service.consultant_knowledge import (
        wiki_allows_current_retrieval,
    )

    ok = tmp_path / "live.md"
    ok.write_text("---\nstatus: current\n---\n现行说明\n", encoding="utf-8")
    design = tmp_path / "plan.md"
    design.write_text("---\nstatus: design\n---\n目标态\n", encoding="utf-8")
    legacy = tmp_path / "old.md"
    legacy.write_text("# 无 frontmatter 存量\n", encoding="utf-8")
    assert wiki_allows_current_retrieval(ok) is True
    assert wiki_allows_current_retrieval(design) is False
    assert wiki_allows_current_retrieval(legacy) is True
