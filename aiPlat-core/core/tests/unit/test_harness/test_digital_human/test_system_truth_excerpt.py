"""代码图/能力图现行短摘 — 机制题取证（非 Layer B 抄规则）。"""
from __future__ import annotations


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


def test_lookup_catalog_wires_code_and_capability_graph():
    from core.apps.digital_human.service.lookup_plan import catalog_by_id, load_source_catalog

    load_source_catalog(reload=True)
    by = catalog_by_id()
    assert by["code_graph"].skill == "query_platform_knowledge"
    assert by["capability_graph"].skill == "query_platform_knowledge"


def test_answer_audit_no_longer_skips_code_graph():
    from core.apps.digital_human.service import answer_audit as aa

    assert "code_graph" not in aa._UNWIRED
    assert "capability_graph" not in aa._UNWIRED
