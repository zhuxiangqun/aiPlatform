"""answer_audit：卫生门 + 独立裁决三态。"""
from __future__ import annotations

import pytest

from core.apps.digital_human.service.answer_audit import (
    Citation,
    append_citation_footer,
    build_cited_evidence,
    independent_judge_enabled,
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
    assert "未接线" in v.reason or "不可背书" in v.reason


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


def test_hygiene_pass_without_judge_is_partial_not_trusted():
    """跳过独立裁决时，卫生通过也不得因硬规标 trusted。"""
    import asyncio

    page = "deliveryPlanProgressPct: 42；hasDomain: true；seeker_id 必填"
    cites = build_cited_evidence(
        ["page_data"],
        question="进度",
        page_data=page,
    )
    assert cites and cites[0].source_id == "page_data"

    v = asyncio.run(
        run_answer_audit(
            question="进度多少",
            answer="当前进度约 42，域已绑定；字段含 seeker_id。",
            citations=cites,
            page_data=page,
            skip_llm=True,
        )
    )
    assert v.status == "partial"
    assert v.refetch_excerpts
    assert any(c.id == "independent_judge" and not c.ok for c in v.checks)


def test_append_citation_footer():
    cites = [
        Citation(source_id="page_data", excerpt="a"),
        Citation(source_id="brief", excerpt="b"),
    ]
    out = append_citation_footer("你好", cites)
    assert "依据：page_data、brief" in out


def test_code_graph_refetch_wired_not_skipped():
    hit = refetch_source("code_graph", question="为什么没有建议业务域")
    assert hit.get("skipped") is not True
    assert hit.get("note") != "skipped_unwired"
    if hit.get("ok"):
        assert "代码图" in str(hit.get("excerpt") or "") or "resolveCustomer" in str(
            hit.get("excerpt") or ""
        )


def test_independent_judge_default_on():
    assert independent_judge_enabled() is True
    assert llm_soft_audit_enabled() is True


@pytest.mark.asyncio
async def test_independent_llm_judge_sets_status(monkeypatch):
    monkeypatch.setenv("AIPLAT_ANSWER_AUDIT_JUDGE", "llm")
    page = "seeker_id name phone " + ("证据填充 " * 20)
    cites = [
        Citation(source_id="page_data", excerpt=page, excerpt_hash="h"),
    ]

    async def _fake(_prompt: str):
        return {"content": '{"status":"untrusted","reason":"捏造字段"}'}

    v = await run_answer_audit(
        question="要什么字段",
        answer="必填 seeker_id、name、phone，以及 passport_scan 与 bank_statement。",
        citations=cites,
        page_data=page,
        llm_generate=_fake,
        skip_llm=False,
    )
    assert v.status == "untrusted"
    assert any(c.id == "independent_judge" and c.ok for c in v.checks)
    monkeypatch.delenv("AIPLAT_ANSWER_AUDIT_JUDGE", raising=False)


@pytest.mark.asyncio
async def test_independent_llm_can_trust(monkeypatch):
    monkeypatch.setenv("AIPLAT_ANSWER_AUDIT_JUDGE", "llm")
    page = "seeker_id name phone"
    cites = [Citation(source_id="page_data", excerpt=page, excerpt_hash="h")]

    async def _fake(_prompt: str):
        return {"content": '{"status":"trusted","reason":"字段均在证据中"}'}

    v = await run_answer_audit(
        question="要什么字段",
        answer="必填 seeker_id、name、phone。",
        citations=cites,
        page_data=page,
        llm_generate=_fake,
        skip_llm=False,
    )
    assert v.status == "trusted"
    monkeypatch.delenv("AIPLAT_ANSWER_AUDIT_JUDGE", raising=False)
