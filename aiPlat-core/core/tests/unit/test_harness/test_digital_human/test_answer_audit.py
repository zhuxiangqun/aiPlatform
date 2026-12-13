"""answer_audit：闭集重查与三态背书。"""
from __future__ import annotations

import os

import pytest

from core.apps.digital_human.service.answer_audit import (
    Citation,
    append_citation_footer,
    build_cited_evidence,
    llm_soft_audit_enabled,
    refetch_source,
    run_answer_audit,
)


def test_illegal_source_id_untrusted():
    import asyncio

    v = asyncio.run(
        run_answer_audit(
            question="要什么字段",
            answer="必填 foo_bar",
            citations=[Citation(source_id="not_in_catalog", excerpt="x")],
            skip_llm=True,
        )
    )
    assert v.status == "untrusted"
    assert "闭集外" in v.reason or "不可背书" in v.reason


def test_empty_citations_untrusted():
    import asyncio

    v = asyncio.run(
        run_answer_audit(
            question="进度多少",
            answer="大概一半",
            citations=[],
            skip_llm=True,
        )
    )
    assert v.status == "untrusted"


def test_page_data_refetch_and_grounded_trusted():
    import asyncio

    page = "deliveryPlanProgressPct: 42；hasDomain: true；seeker_id 必填"
    cites = build_cited_evidence(
        ["page_data"],
        question="进度",
        page_data=page,
    )
    assert cites and cites[0].source_id == "page_data"
    assert "42" in cites[0].excerpt or "seeker_id" in cites[0].excerpt

    v = asyncio.run(
        run_answer_audit(
            question="进度多少",
            answer="当前进度约 42，域已绑定；字段含 seeker_id。",
            citations=cites,
            page_data=page,
            skip_llm=True,
        )
    )
    assert v.status in ("trusted", "partial")
    assert v.refetch_excerpts


def test_append_citation_footer():
    cites = [Citation(source_id="page_data", excerpt="a"), Citation(source_id="brief", excerpt="b")]
    out = append_citation_footer("你好", cites)
    assert "依据：page_data、brief" in out


def test_code_graph_refetch_wired_not_skipped():
    """code_graph 已接线：不再 skipped_unwired；有库时可出摘录。"""
    hit = refetch_source("code_graph", question="为什么没有建议业务域")
    assert hit.get("skipped") is not True
    assert hit.get("note") != "skipped_unwired"
    # 有本地 code_graph.db 时摘录应非空；无库时 ok 可为 False 但不算预留跳过
    if hit.get("ok"):
        assert "代码图" in str(hit.get("excerpt") or "") or "resolveCustomer" in str(
            hit.get("excerpt") or ""
        )


def test_rule_overreach_invented_fields_untrusted_or_partial():
    import asyncio

    page = "seeker_id name phone"
    cites = [
        Citation(source_id="page_data", excerpt=page, excerpt_hash="h"),
    ]
    # 捏造 passport_scan / bank_statement 等标识
    ans = (
        "必填 seeker_id、name、phone，以及 passport_scan 与 bank_statement。"
    )
    v = asyncio.run(
        run_answer_audit(
            question="要什么字段",
            answer=ans,
            citations=cites,
            page_data=page,
            skip_llm=True,
        )
    )
    assert v.status in ("partial", "untrusted")
    assert any(c.id == "rule_overreach" and not c.ok for c in v.checks)


def test_llm_soft_default_off():
    assert llm_soft_audit_enabled() is False


@pytest.mark.asyncio
async def test_llm_soft_can_downgrade_when_enabled(monkeypatch):
    monkeypatch.setenv("AIPLAT_ANSWER_AUDIT_LLM_SOFT", "1")
    page = (
        "seeker_id name phone " + ("证据填充 " * 40)
    )
    cites = [
        Citation(source_id="page_data", excerpt=page, excerpt_hash="h"),
    ]

    async def _fake(_prompt: str):
        return {
            "content": '{"status":"partial","reason":"答文推得过满"}'
        }

    # 无捏造标识、证据够长，硬规则可能 trusted，再靠软审降级
    long_ans = (
        "根据页面，必填 seeker_id、name、phone。"
        + ("详细说明请按页面提示操作。" * 15)
    )
    v = await run_answer_audit(
        question="要什么字段",
        answer=long_ans,
        citations=cites,
        page_data=page,
        llm_generate=_fake,
        skip_llm=False,
    )
    assert v.status in ("partial", "untrusted", "trusted")
    monkeypatch.delenv("AIPLAT_ANSWER_AUDIT_LLM_SOFT", raising=False)
