"""answer_audit：卫生门 + 独立裁决三态。"""
from __future__ import annotations

import pytest

from core.apps.digital_human.service.evidence_excerpt import (
    format_dom_excerpt,
    format_page_data_excerpt,
)
from core.apps.digital_human.service.answer_audit import (
    AuditCheck,
    AuditVerdict,
    Citation,
    _reconcile_audit_axes,
    append_citation_footer,
    apply_audit_curation_policy,
    build_audit_decision_state,
    build_cited_evidence,
    build_independent_judge_prompt,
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


def test_menu_nav_without_brief_citation_untrusted():
    """跨页「在哪里创建团队」只引用本页 → 不可背书。"""
    import asyncio

    page = "团队配置 Agent 研发团队（默认）；工厂状态一行: 项目3"
    cites = build_cited_evidence(
        ["page_data", "page_dom"],
        question="在哪里创建团队？",
        page_data=page,
    )
    v = asyncio.run(
        run_answer_audit(
            question="在哪里创建团队？",
            answer="在应用工厂「团队配置」里点 Agent 研发团队。",
            citations=cites,
            page_data=page,
            skip_llm=True,
        )
    )
    assert v.status == "untrusted"
    assert any(c.id == "menu_nav_needs_brief" and not c.ok for c in v.checks)


def test_audit_decision_state_roles_and_flags():
    """证据包分栏 QUESTION/ANSWER/REFETCH，含 menu_nav/has_brief 旗标。"""
    state = build_audit_decision_state(
        verdict=AuditVerdict(status="partial", reason="卫生门通过，待独立裁决"),
        answer="在工厂团队配置里创建。",
        refetch_blob="页面 DOM：团队配置",
        question="在哪里创建团队？",
        include_text=True,
        has_brief=False,
        menu_nav=True,
        cited_sources=["page_data", "page_dom"],
    )
    assert "QUESTION:" in state
    assert "ANSWER UNDER REVIEW:" in state
    assert "REFETCH EVIDENCE:" in state
    assert "menu_nav=1" in state
    assert "has_brief=0" in state
    assert "page_data" in state


def test_reconcile_menu_miss_downgrades_trusted():
    status, concern, note = _reconcile_audit_axes(
        "trusted",
        concern="menu_miss",
        passable_noul=0.8,
        risk_score=0.2,
        menu_nav=True,
    )
    assert status == "untrusted"
    assert concern == "menu_miss"
    assert "menu_miss" in note


def test_reconcile_low_passable_downgrades_trusted():
    status, concern, _ = _reconcile_audit_axes(
        "trusted",
        concern="none",
        passable_noul=0.3,
        risk_score=0.1,
        menu_nav=False,
    )
    assert status == "partial"
    assert concern == "none"


def test_dom_excerpt_from_structured_page_map_without_json_text():
    """文本无页面地图JSON 时仍从 page_map 抽控件和表单。"""
    out = format_dom_excerpt(
        "路由: /diagnostics/fde；页名: 应用工厂",
        question="审批怎么点，技术栈显示 Java",
        page_map={
            "headings": ["应用工厂"],
            "buttons": [{"label": "审批"}, {"label": "部署"}],
            "fields": [{"label": "现有技术栈 (选填)", "value": "Java"}],
            "tabs": [],
            "dialogs": [],
        },
    )
    assert "审批" in out
    assert "Java" in out


def test_dom_excerpt_keeps_form_value_asked_in_question():
    payload = (
        '页面地图JSON:{"fields":['
        '{"label":"客户搜索","value":""},'
        '{"label":"现有技术栈 (选填)","value":"Java"}'
        '],"buttons":[{"label":"打开交付计划（规格/诚实锁）"}]}'
    )
    out = format_dom_excerpt(
        payload,
        question="需求文档技术栈是 python，现在显示的是 Java",
    )
    assert "现有技术栈" in out
    assert "Java" in out


def test_page_data_excerpt_pins_question_tokens():
    page = "；".join(
        [
            "screen: 计划驾驶舱",
            "deliveryPlanProgressPct: 12",
            "guideGlossary: " + ("名词解释填充 " * 40),
            "existing_tech_stack: Java",
        ]
    )
    out = format_page_data_excerpt(
        page,
        max_chars=220,
        question="上传需求文档技术栈是 python 吗，现在显示 Java",
    )
    assert "Java" in out
    assert "现有技术栈" in out or "existing_tech_stack" in out


def test_page_data_excerpt_pins_factory_status_under_budget():
    """工厂状态题：短计数/hop 须进 400 字审计摘，避免判编造。"""
    page = "；".join(
        [
            "本页说明: " + ("应用工厂长说明填充字 " * 30),
            "项目简表: " + ("proj|paused|" * 40),
            "工厂状态一行: 项目3|跑中0|完成1|暂停2|失败0|部署0",
            "跑中数: 0",
            "完成数: 1",
            "暂停数: 2",
            "已部署应用数: 0",
            "当前卡住阶段: 测试经理",
            "当前 hop 实况: 有效 hop N=12 · 成功率 50%",
            "工厂如何停止: 本页无终止专用钮；可点重新构建续跑",
        ]
    )
    out = format_page_data_excerpt(
        page,
        max_chars=400,
        question="现在处于什么状态？测试经理卡住了吗？",
    )
    assert "跑中" in out or "完成" in out or "暂停" in out or "工厂状态一行" in out
    assert "测试经理" in out or "hop" in out.lower() or "N=12" in out


def test_page_data_excerpt_keeps_map_form_after_strip():
    """剥地图后仍保留表单键值，避免审计重查丢「现有技术栈=Java」。"""
    payload = (
        "screen: 诊断；activeTabPlain: 评估；"
        '页面地图JSON:{"fields":['
        '{"label":"客户搜索","value":""},'
        '{"label":"现有技术栈 (选填)","value":"Java"}'
        '],"buttons":[{"label":"提交诊断"}]}'
    )
    out = format_page_data_excerpt(
        payload,
        max_chars=280,
        question="从上传的需求规格说明书里看不出使用的技术栈吗？",
    )
    assert "现有技术栈" in out
    assert "Java" in out
    assert "页面地图JSON" not in out


def test_append_citation_footer():
    cites = [
        Citation(source_id="page_data", excerpt="a"),
        Citation(source_id="brief", excerpt="b"),
    ]
    out = append_citation_footer("你好", cites)
    assert "溯源：" in out
    assert "pageData" in out
    assert "简报" in out


def test_code_graph_refetch_wired_not_skipped():
    hit = refetch_source("code_graph", question="为什么没有建议业务域")
    assert hit.get("skipped") is not True
    assert hit.get("note") != "skipped_unwired"
    excerpt = str(hit.get("excerpt") or "")
    # 有库命中则必须是代码图短摘；空库则 ok=False + notes，禁止用 CAPABILITIES 冒充
    if hit.get("ok"):
        assert "代码图" in excerpt or "resolveCustomer" in excerpt
        assert "AUTO-STATS" not in excerpt
    else:
        assert "AUTO-STATS" not in excerpt
        note = str(hit.get("note") or "")
        assert note  # code_graph_empty / no_hit 等


def test_independent_judge_default_on():
    assert independent_judge_enabled() is True
    assert llm_soft_audit_enabled() is True


def test_independent_judge_prompt_honest_absence_rules():
    """诚实缺席不降级；多轴 JSON；编造例子 → overclaim。"""
    prompt = build_independent_judge_prompt(
        "从上传的需求规格说明书里看不出使用的技术栈吗？",
        "本页未见 requirement_text；表单现有技术栈=本地语音模型。",
        "现有技术栈=本地语音模型,私有部署",
    )
    assert "诚实缺席" in prompt
    assert "primary_concern" in prompt
    assert "overclaim" in prompt
    assert "passable" in prompt
    assert "本地语音模型" in prompt


def test_page_data_excerpt_keeps_voice_stack_form_value():
    """本轮真实表单值进重查摘要，避免审计用上轮 Java 对不上。"""
    payload = (
        "screen: 诊断；activeTabPlain: 评估；"
        '页面地图JSON:{"fields":['
        '{"label":"现有技术栈 (选填)",'
        '"value":"本地语音模型,私有部署,外部模型调用字段审计"}'
        '],"buttons":[{"label":"完成本步 / 刷新进度"}]}'
    )
    out = format_page_data_excerpt(
        payload,
        max_chars=280,
        question="从上传的需求规格说明书里看不出使用的技术栈吗？",
    )
    assert "现有技术栈" in out
    assert "本地语音模型" in out
    assert "Java" not in out


def test_audit_judge_mode_defaults_to_ollaya(monkeypatch):
    from core.apps.digital_human.service.answer_audit import audit_judge_mode

    monkeypatch.delenv("AIPLAT_ANSWER_AUDIT_JUDGE", raising=False)
    assert audit_judge_mode() == "ollaya"


@pytest.mark.asyncio
async def test_independent_ollaya_judge_via_platform_entry(monkeypatch):
    """默认 ollaya：经 independent_decide，不走 LLM。"""
    import core.harness.decision_shadow as ds
    from core.apps.digital_human.service.answer_audit import run_answer_audit

    monkeypatch.setenv("AIPLAT_ANSWER_AUDIT_JUDGE", "ollaya")
    monkeypatch.setattr(
        ds,
        "independent_decide",
        lambda **kwargs: {
            "ok": True,
            "shadow_choice": "untrusted",
            "confidence": 0.8,
            "probs": {"trusted": 0.05, "partial": 0.15, "untrusted": 0.8},
        },
    )

    page = "seeker_id name phone " + ("证据填充 " * 20)
    cites = [
        Citation(source_id="page_data", excerpt=page, excerpt_hash="h"),
    ]

    async def _should_not_llm(_prompt: str):
        raise AssertionError("ollaya mode must not call LLM judge")

    v = await run_answer_audit(
        question="要什么字段",
        answer="必填 seeker_id、name、phone，以及 passport_scan 与 bank_statement。",
        citations=cites,
        page_data=page,
        llm_generate=_should_not_llm,
        skip_llm=False,
    )
    assert v.status == "untrusted"
    assert any(
        c.id == "independent_judge" and c.ok and c.detail == "ollaya" for c in v.checks
    )
    monkeypatch.delenv("AIPLAT_ANSWER_AUDIT_JUDGE", raising=False)


@pytest.mark.asyncio
async def test_ollaya_mode_failure_does_not_fallback_to_llm(monkeypatch):
    """强制 ollaya：decide 失败 → unavailable，禁止偷换 LLM。"""
    import core.harness.decision_shadow as ds
    from core.apps.digital_human.service.answer_audit import run_answer_audit

    monkeypatch.setenv("AIPLAT_ANSWER_AUDIT_JUDGE", "ollaya")
    monkeypatch.setattr(
        ds,
        "independent_decide",
        lambda **kwargs: {"ok": False, "drop_reason": "timeout"},
    )
    page = "seeker_id name phone " + ("证据填充 " * 20)
    cites = [Citation(source_id="page_data", excerpt=page, excerpt_hash="h")]

    async def _should_not_llm(_prompt: str):
        raise AssertionError("ollaya mode must not fall back to LLM")

    v = await run_answer_audit(
        question="要什么字段",
        answer="必填 seeker_id、name、phone。",
        citations=cites,
        page_data=page,
        llm_generate=_should_not_llm,
        skip_llm=False,
    )
    assert v.status == "partial"
    assert "不可用" in (v.reason or "")
    assert any(
        c.id == "independent_judge" and (not c.ok) and c.detail == "unavailable"
        for c in v.checks
    )
    monkeypatch.delenv("AIPLAT_ANSWER_AUDIT_JUDGE", raising=False)


@pytest.mark.asyncio
async def test_ollaya_mode_failure_does_not_fallback_to_llm(monkeypatch):
    """强制 ollaya：decide 失败 → unavailable，禁止偷换 LLM。"""
    import core.harness.decision_shadow as ds
    from core.apps.digital_human.service.answer_audit import run_answer_audit

    monkeypatch.setenv("AIPLAT_ANSWER_AUDIT_JUDGE", "ollaya")
    monkeypatch.setattr(
        ds,
        "independent_decide",
        lambda **kwargs: {"ok": False, "drop_reason": "timeout"},
    )
    page = "seeker_id name phone " + ("证据填充 " * 20)
    cites = [Citation(source_id="page_data", excerpt=page, excerpt_hash="h")]

    async def _should_not_llm(_prompt: str):
        raise AssertionError("ollaya mode must not fall back to LLM")

    v = await run_answer_audit(
        question="要什么字段",
        answer="必填 seeker_id、name、phone。",
        citations=cites,
        page_data=page,
        llm_generate=_should_not_llm,
        skip_llm=False,
    )
    assert v.status == "partial"
    assert "不可用" in (v.reason or "")
    assert any(
        c.id == "independent_judge" and (not c.ok) and c.detail == "unavailable"
        for c in v.checks
    )
    monkeypatch.delenv("AIPLAT_ANSWER_AUDIT_JUDGE", raising=False)


@pytest.mark.asyncio
async def test_independent_llm_judge_sets_status(monkeypatch):
    monkeypatch.setenv("AIPLAT_ANSWER_AUDIT_JUDGE", "llm")
    page = "seeker_id name phone " + ("证据填充 " * 20)
    cites = [
        Citation(source_id="page_data", excerpt=page, excerpt_hash="h"),
    ]

    async def _fake(_prompt: str):
        return {
            "content": (
                '{"status":"untrusted","primary_concern":"overclaim",'
                '"passable":0.2,"review_risk":0.8,"reason":"捏造字段"}'
            )
        }

    v = await run_answer_audit(
        question="要什么字段",
        answer="必填 seeker_id、name、phone，以及 passport_scan 与 bank_statement。",
        citations=cites,
        page_data=page,
        llm_generate=_fake,
        skip_llm=False,
    )
    assert v.status == "untrusted"
    assert v.primary_concern == "overclaim"
    assert "捏造" in (v.reason or "")
    assert any(c.id == "independent_judge" and c.ok for c in v.checks)
    assert any(c.id == "judge_analysis" and "捏造" in (c.detail or "") for c in v.checks)
    monkeypatch.delenv("AIPLAT_ANSWER_AUDIT_JUDGE", raising=False)


@pytest.mark.asyncio
async def test_independent_llm_can_trust(monkeypatch):
    monkeypatch.setenv("AIPLAT_ANSWER_AUDIT_JUDGE", "llm")
    page = "seeker_id name phone"
    cites = [Citation(source_id="page_data", excerpt=page, excerpt_hash="h")]

    async def _fake(_prompt: str):
        return {
            "content": (
                '{"status":"trusted","primary_concern":"none",'
                '"passable":0.9,"review_risk":0.1,"reason":"字段均在证据中"}'
            )
        }

    v = await run_answer_audit(
        question="要什么字段",
        answer="必填 seeker_id、name、phone。",
        citations=cites,
        page_data=page,
        llm_generate=_fake,
        skip_llm=False,
    )
    assert v.status == "trusted"
    assert v.primary_concern == "none"
    assert "字段均在证据中" in (v.reason or "")
    assert v.curation_suitable == "recommend"
    monkeypatch.delenv("AIPLAT_ANSWER_AUDIT_JUDGE", raising=False)


def test_apply_audit_curation_policy_soft_untrusted_to_caution():
    """低把握 + 软主因：untrusted→partial，策展 caution，非 avoid。"""
    v = apply_audit_curation_policy(
        AuditVerdict(
            status="untrusted",
            reason="独立裁决：不可背书",
            primary_concern="thin_evidence",
            checks=[AuditCheck("refetch_nonempty", True, "ok")],
        ),
        confidence=0.25,
    )
    assert v.soft_advisory is True
    assert v.status == "partial"
    assert v.curation_suitable == "caution"
    assert "策展" in (v.curation_hint or "") or "入库" in (v.curation_hint or "")
    d = v.to_dict()
    assert d.get("soft_advisory") is True
    assert d.get("curation_suitable") == "caution"


def test_apply_audit_curation_policy_hard_untrusted_avoid():
    """高把握硬主因：维持 untrusted + avoid。"""
    v = apply_audit_curation_policy(
        AuditVerdict(
            status="untrusted",
            reason="独立裁决：不可背书",
            primary_concern="menu_miss",
            checks=[AuditCheck("refetch_nonempty", True, "ok")],
        ),
        confidence=0.85,
    )
    assert v.soft_advisory is False
    assert v.status == "untrusted"
    assert v.curation_suitable == "avoid"


def test_apply_audit_curation_policy_hygiene_fail_avoid():
    v = apply_audit_curation_policy(
        AuditVerdict(
            status="untrusted",
            reason="无可背书的依据声明",
            checks=[AuditCheck("citation_exists", False, "empty")],
        )
    )
    assert v.curation_suitable == "avoid"
    assert v.to_dict().get("curation_hint")
