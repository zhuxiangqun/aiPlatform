"""N06 deepen：统一 Query Gateway（含 materials/graphrag → F.1）；certified 恒 false。"""
from __future__ import annotations

from pathlib import Path

import pytest

from core.api.core_facade import (
    ensure_unified_query_route,
    evaluate_fact_unified_query_gateway_gate,
    fact_ledger_run_unified_query_gateway_suite,
    get_unified_query_gateway_routes,
    graphrag_to_f1_envelope,
    materials_chat_to_f1_envelope,
)
from core.harness.knowledge_pipeline.fact_ledger import (
    FactLedgerError,
    UNIFIED_QUERY_GATEWAY_ROUTES,
    evaluate_unified_query_gateway_gate,
    require_unified_query_route,
    run_unified_query_gateway_suite,
    unified_query_gateway_routes,
)
from core.apps.evaluation.query_abstain_citations import (
    attach_graphrag_n21_envelope,
)

ROOT = Path(__file__).resolve().parents[6]


def test_routes_declare_fact_object_set_wiki_index_materials_graphrag():
    """路由轴含 fact/object_set/wiki/index/materials_chat/graphrag。"""
    meta = unified_query_gateway_routes()
    assert list(meta["routes"]) == list(UNIFIED_QUERY_GATEWAY_ROUTES)
    assert meta["routes"] == [
        "fact",
        "object_set",
        "wiki",
        "index",
        "materials_chat",
        "graphrag",
    ]
    assert meta["wiki_index_routes"] is True
    assert meta["materials_chat_route"] is True
    assert meta["materials_nonrag_gateway"] is True
    assert meta["graphrag_route"] is True
    assert meta["certified"] is False
    assert require_unified_query_route("FACT") == "fact"
    assert require_unified_query_route("wiki") == "wiki"
    assert require_unified_query_route("INDEX") == "index"
    assert require_unified_query_route("materials_chat") == "materials_chat"
    assert require_unified_query_route("GRAPHRAG") == "graphrag"
    with pytest.raises(FactLedgerError, match="unsupported route"):
        require_unified_query_route("foobar_route")


@pytest.mark.asyncio
async def test_suite_and_gate_honesty():
    """套件全绿且 certified / n06_full 恒 false；graphrag 门槛必填。"""
    suite = await run_unified_query_gateway_suite()
    assert suite["ok"] is True
    assert suite["passed"] == 9
    assert suite["wiki_index_routes"] is True
    assert suite["materials_chat_route"] is True
    assert suite["materials_nonrag_gateway"] is True
    assert suite["graphrag_route"] is True
    assert suite["certified"] is False
    assert suite["n06_full_conformance"] is False
    gate = evaluate_unified_query_gateway_gate(suite)
    assert gate["ok"] is True
    assert gate["certified"] is False
    assert gate["wiki_index_routes"] is True
    assert gate["materials_chat_route"] is True
    assert gate["materials_nonrag_gateway"] is True
    assert gate["graphrag_route"] is True
    bad = dict(suite)
    bad["n06_full_conformance"] = True
    honesty = evaluate_unified_query_gateway_gate(bad)
    assert honesty["ok"] is False
    assert "honesty_certified_flag_forbidden" in honesty["issues"]
    missing_flag = dict(suite)
    missing_flag.pop("graphrag_route", None)
    flag_gate = evaluate_unified_query_gateway_gate(missing_flag)
    assert flag_gate["ok"] is False
    assert "graphrag_route_required" in flag_gate["issues"]


@pytest.mark.asyncio
async def test_facade_unified_gateway():
    """Facade 路由轴与套件/门槛门。"""
    meta = get_unified_query_gateway_routes()
    assert "materials_chat" in meta["routes"]
    assert "graphrag" in meta["routes"]
    assert meta["materials_chat_route"] is True
    assert meta["graphrag_route"] is True
    assert ensure_unified_query_route("object_set") == "object_set"
    assert ensure_unified_query_route("materials_chat") == "materials_chat"
    assert ensure_unified_query_route("graphrag") == "graphrag"
    suite = await fact_ledger_run_unified_query_gateway_suite()
    assert suite["ok"] is True
    gate = evaluate_fact_unified_query_gateway_gate(suite)
    assert gate["ok"] is True
    assert gate["certified"] is False
    f1 = materials_chat_to_f1_envelope(
        tenant_id="n06-facade",
        output={
            "answer": "x",
            "citations": [{"source": "wiki:X", "text": "x"}],
            "strategy": "direct_retrieve",
        },
    )
    assert f1.get("abstained") is False
    assert str(f1.get("route_reason") or "").startswith("unified:materials_chat:")
    sc = materials_chat_to_f1_envelope(
        tenant_id="n06-facade",
        output={
            "answer": "hi",
            "citations": [],
            "strategy": "trivial_bypass",
            "intent": "trivial",
            "quality": "trivial",
        },
        kind="shortcut",
    )
    assert sc.get("abstained") is False
    assert sc.get("answer") == "hi"
    assert str(sc.get("route_reason") or "").endswith(":trivial")
    gf1 = graphrag_to_f1_envelope(
        tenant_id="n06-facade",
        result={
            "mode": "graphrag",
            "chunks": [{"title": "T", "content": "c", "source": "wiki:T"}],
        },
        query="q",
    )
    assert gf1.get("abstained") is False
    assert str(gf1.get("route_reason") or "").startswith("unified:graphrag:")


def test_graphrag_attach_gateway_f1_with_tenant():
    """GraphRAG attach 在 tenant 非空时挂 gateway_f1。"""
    out = attach_graphrag_n21_envelope(
        {
            "mode": "graphrag",
            "chunks": [{"title": "A", "content": "a", "source": "wiki:A"}],
        },
        query="q",
        tenant_id="n06-gr",
    )
    assert out["n21_query"]["abstained"] is False
    assert out["gateway_f1"]["abstained"] is False
    assert str(out["gateway_f1"].get("route_reason") or "").startswith(
        "unified:graphrag:"
    )


def test_docs_and_wiring_state():
    """核心与 Facade 符号接线。"""
    gates = (
        ROOT
        / "aiPlat-core"
        / "core"
        / "apps"
        / "evaluation"
        / "fact_ledger_gateway_gates.py"
    )
    gtxt = gates.read_text(encoding="utf-8")
    assert "UNIFIED_QUERY_GATEWAY_ROUTES" in gtxt
    assert "materials_chat_to_f1_envelope" in gtxt
    assert "graphrag_to_f1_envelope" in gtxt
    assert "materials_chat_route" in gtxt
    assert "materials_nonrag_gateway" in gtxt
    assert "graphrag_route" in gtxt
    fl = (
        ROOT
        / "aiPlat-core"
        / "core"
        / "harness"
        / "knowledge_pipeline"
        / "fact_ledger.py"
    )
    text = fl.read_text(encoding="utf-8")
    assert "async def unified_query_gateway(" in text
    assert "run_unified_query_gateway_suite" in text
    # F2：gateway 符号经 CoreFacade 再导出；源文件注释/导入须可追溯。
    assert "fact_ledger_gateway_gates" in text or "core.api.core_facade" in text
    assert "_n21_to_f1_envelope" in text or "materials_chat_to_f1_envelope" in text
    facade = ROOT / "aiPlat-core" / "core" / "api" / "core_facade.py"
    fct = facade.read_text(encoding="utf-8")
    assert "fact_ledger_unified_query_gateway" in fct
    assert "materials_chat_to_f1_envelope" in fct
    assert "graphrag_to_f1_envelope" in fct
    assert "fact_ledger_gateway_gates" in fct
    mc = (
        ROOT
        / "aiPlat-core"
        / "core"
        / "apps"
        / "agents"
        / "materials_chat.py"
    )
    mct = mc.read_text(encoding="utf-8")
    assert "materials_chat_to_f1_envelope" in mct
    assert "gateway_f1" in mct
    assert 'kind="shortcut"' in mct
    assert 'kind="cache_hit"' in mct
    ret = (
        ROOT
        / "aiPlat-core"
        / "core"
        / "apps"
        / "evaluation"
        / "retriever.py"
    )
    rtxt = ret.read_text(encoding="utf-8")
    assert "tenant_id=tenant_id" in rtxt
    assert "attach_graphrag_n21_envelope" in rtxt
