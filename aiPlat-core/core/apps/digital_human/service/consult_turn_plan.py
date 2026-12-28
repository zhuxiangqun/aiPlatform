"""小朱一轮理解契约：澄清 + 选源 + 问句理解（QuestionFrame）同一次 LLM。

非目标：不替代 Agent 定稿；不开放 CRAG；不让模型自造源 id / 自造字段标签。
入口：``decide_consult_turn_plan`` / ``parse_turn_plan_response`` / ``turn_plan_to_ask_spec``。
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)

_ASK_TYPES = frozenset(
    {"howto", "next_step", "status", "fields", "concept", "other"}
)
_MAX_OPTIONS = 4
_MAX_QUESTION = 160
_MAX_INTERPRETED = 160
_MAX_FOCUS = 6
_CLARIFY_PREFIX = "请先确认一件事："


@dataclass
class ConsultTurnPlan:
    """本轮唯一理解契约（管道侧）。

    Attributes:
        action: ask=追问；proceed=继续取证作答。
        question: 追问正文。
        options: 可选短选项。
        ask_type: 粗意图（供 verify / prompt）。
        need_screen: 是否须画面证据（DOM/pageData）。
        need_knowledge: 是否须知识 Skill。
        sources: 闭集权威源 id（有序）。
        interpreted_ask: 理解复述（用户到底要什么）。
        evidence_focus: 本页短摘中已有字段标签子集（对题依据）。
        reason: 内部理由。
        fallback: 是否走了规则/默认降级。
        raw_model: 模型原文摘要。
    """

    action: str = "proceed"
    question: str = ""
    options: List[str] = field(default_factory=list)
    ask_type: str = "other"
    need_screen: bool = False
    need_knowledge: bool = False
    sources: List[str] = field(default_factory=list)
    interpreted_ask: str = ""
    evidence_focus: List[str] = field(default_factory=list)
    reason: str = ""
    fallback: bool = False
    raw_model: str = ""


def _labels_from_page_text(page_text: str) -> List[str]:
    """从本页短摘/pageData 抽出可勾选字段标签。

    Args:
        page_text: page_summary 或 page_data。
    """
    from core.apps.digital_human.service.answer_chain import parse_evidence_fields

    fields = parse_evidence_fields(page_text or "")
    return list(fields.keys())


def _sanitize_question_frame(
    data: Dict[str, Any],
    *,
    question: str,
    ask_type: str,
    allowed_labels: Sequence[str],
) -> Dict[str, Any]:
    """校验并裁剪 QuestionFrame：只保留复述 + evidence_focus。

    Args:
        data: 模型 JSON（或空）。
        question: 用户原问。
        ask_type: 已规范化 ask_type（保留形参供调用方兼容，不驱动目标表）。
        allowed_labels: 本页短摘可勾选标签。
    """
    _ = ask_type
    allowed = {str(x).strip() for x in allowed_labels if str(x).strip()}
    interpreted = str(
        data.get("interpreted_ask") or data.get("understood") or ""
    ).strip()
    if not interpreted:
        interpreted = (question or "").strip()[:_MAX_INTERPRETED]
    else:
        interpreted = interpreted[:_MAX_INTERPRETED]

    focus_raw = (
        data.get("evidence_focus")
        if isinstance(data.get("evidence_focus"), list)
        else []
    )
    focus: List[str] = []
    for lab in focus_raw:
        name = str(lab).strip()
        if name and name in allowed and name not in focus:
            focus.append(name)
        if len(focus) >= _MAX_FOCUS:
            break
    if not focus and allowed:
        # 降级：保留短摘全部标签（截断），避免理解失败后 focus 全空
        focus = list(allowed)[:_MAX_FOCUS]

    return {
        "interpreted_ask": interpreted,
        "evidence_focus": focus,
    }


def consult_turn_plan_enabled() -> bool:
    """是否启用合并理解；关则调用方应回退双 LLM 旧路。

    Returns:
        默认开；``AIPLAT_XIAOZHU_TURN_PLAN=0`` 关。
    """
    raw = str(os.environ.get("AIPLAT_XIAOZHU_TURN_PLAN") or "1").strip().lower()
    if os.environ.get("PYTEST_CURRENT_TEST") and "AIPLAT_XIAOZHU_TURN_PLAN" not in os.environ:
        # 单测未显式开时仍允许测 parse；decide 路径由调用方注入 llm_generate
        return True
    return raw not in ("0", "false", "off")


def _extract_json_obj(text: str) -> Optional[Dict[str, Any]]:
    """从模型输出抽出 JSON 对象。"""
    blob = (text or "").strip()
    if not blob:
        return None
    if blob.startswith("```"):
        blob = blob.strip("`")
        if blob.lower().startswith("json"):
            blob = blob[4:].lstrip()
    try:
        data = json.loads(blob)
        return data if isinstance(data, dict) else None
    except Exception:
        logger.debug("consult_turn_plan json.loads failed", exc_info=True)
    start = blob.find("{")
    end = blob.rfind("}")
    if start >= 0 and end > start:
        try:
            data = json.loads(blob[start : end + 1])
            return data if isinstance(data, dict) else None
        except Exception:
            return None
    return None


def _fallback_plan(
    question: str,
    page_data: str = "",
    *,
    reason: str,
    page_summary: str = "",
) -> ConsultTurnPlan:
    """LLM 失败时：规则粗意图 + 默认选源 + 默认 QuestionFrame。"""
    from core.apps.digital_human.service.answer_chain import understand_ask
    from core.apps.digital_human.service.lookup_plan import default_lookup_plan
    from core.apps.digital_human.service.platform_status_brief import (
        asks_menu_navigation,
    )

    spec = understand_ask(question, page_data)
    lookup = default_lookup_plan(reason=reason)
    menu_nav = asks_menu_navigation(question)
    need_screen = bool(
        (not menu_nav)
        and (
            spec.need_page_facts
            or spec.ask_type in ("howto", "next_step", "status", "fields")
        )
    )
    need_knowledge = bool(
        spec.need_domain_schema or spec.ask_type in ("fields", "concept")
    )
    sources = list(lookup.sources or [])
    if menu_nav:
        # 为什么：菜单导航必须 brief 在前，禁止只锁本页 DOM
        sources = ["brief"] + [s for s in sources if s != "brief"]
        if "page_data" not in sources:
            sources.append("page_data")
    elif need_screen and "page_dom" not in sources and "page_data" not in sources:
        sources = ["page_dom", "page_data"] + [
            s for s in sources if s not in ("page_dom", "page_data")
        ]
    ask_type = spec.ask_type or "other"
    frame = _sanitize_question_frame(
        {},
        question=question,
        ask_type=ask_type,
        allowed_labels=_labels_from_page_text(page_summary or page_data),
    )
    return ConsultTurnPlan(
        action="proceed",
        ask_type=ask_type,
        need_screen=need_screen,
        need_knowledge=need_knowledge,
        sources=sources[:4],
        interpreted_ask=frame["interpreted_ask"],
        evidence_focus=list(frame["evidence_focus"]),
        reason=reason[:160],
        fallback=True,
    )


def parse_turn_plan_response(
    raw: str,
    *,
    question: str = "",
    page_data: str = "",
    page_summary: str = "",
) -> ConsultTurnPlan:
    """解析合并理解 JSON；非法则规则降级。

    Args:
        raw: 模型原文。
        question: 用户问句（降级用）。
        page_data: pageData（降级用）。
        page_summary: 本页短摘（校验 evidence_focus）。
    """
    from core.apps.digital_human.service.lookup_plan import (
        plan_from_source_ids,
        validate_sources,
    )

    data = _extract_json_obj(raw) or {}
    if not data:
        return _fallback_plan(
            question,
            page_data,
            reason="llm_json_parse_failed",
            page_summary=page_summary,
        )

    action = str(data.get("action") or "").strip().lower()
    if action in ("clarify", "ask_user"):
        action = "ask"
    if action != "ask":
        action = "proceed"

    ask_type = str(data.get("ask_type") or "other").strip().lower()
    if ask_type not in _ASK_TYPES:
        ask_type = "other"

    from core.apps.digital_human.service.platform_status_brief import (
        asks_menu_navigation,
    )

    menu_nav = asks_menu_navigation(question)
    need_screen = bool(data.get("need_screen"))
    need_knowledge = bool(data.get("need_knowledge"))
    if menu_nav:
        need_screen = False
        if ask_type == "other":
            ask_type = "howto"
    elif ask_type in ("howto", "next_step", "status"):
        need_screen = True
    if ask_type in ("fields", "concept"):
        need_knowledge = True

    srcs_raw = data.get("sources") if isinstance(data.get("sources"), list) else []
    sources = validate_sources([str(x) for x in srcs_raw])
    if not sources:
        sources = list(
            plan_from_source_ids(
                (
                    ["brief", "page_data"]
                    if menu_nav
                    else (
                        ["page_data", "page_dom"]
                        if need_screen
                        else ["page_data", "brief"]
                    )
                ),
                reason="turn_plan_empty_sources",
            ).sources
        )
    if menu_nav:
        sources = ["brief"] + [s for s in sources if s != "brief"]
        sources = sources[:4]
    elif need_screen and "page_dom" not in sources and "page_data" not in sources:
        sources = ["page_dom", "page_data"] + [
            s for s in sources if s not in ("page_dom", "page_data")
        ]
        sources = sources[:4]
    if need_knowledge and not any(
        s in sources
        for s in (
            "domain_yaml",
            "capabilities",
            "wiki_controlled",
            "capability_graph",
            "code_graph",
        )
    ):
        # 不硬塞具体图；留待 Agent 调知识 Skill；sources 可含 capabilities 占位
        if "capabilities" not in sources and len(sources) < 4:
            sources = list(sources) + ["capabilities"]

    q_ask = str(data.get("question") or data.get("reply") or "").strip()
    opts_raw = data.get("options") if isinstance(data.get("options"), list) else []
    options = [str(o).strip() for o in opts_raw if str(o).strip()][:_MAX_OPTIONS]

    if action == "ask" and not q_ask:
        return _fallback_plan(
            question,
            page_data,
            reason="ask_without_question",
            page_summary=page_summary,
        )

    frame = _sanitize_question_frame(
        data,
        question=question,
        ask_type=ask_type,
        allowed_labels=_labels_from_page_text(page_summary or page_data),
    )

    return ConsultTurnPlan(
        action=action,
        question=q_ask[:_MAX_QUESTION],
        options=options,
        ask_type=ask_type,
        need_screen=need_screen,
        need_knowledge=need_knowledge,
        sources=list(sources)[:4],
        interpreted_ask=frame["interpreted_ask"],
        evidence_focus=list(frame["evidence_focus"]),
        reason=str(data.get("reason") or "")[:160],
        fallback=False,
        raw_model=(raw or "")[:240],
    )


def turn_plan_to_ask_spec(plan: ConsultTurnPlan, question: str = ""):
    """把 TurnPlan 投影为 AskSpec（verify / prompt 唯一意图源）。

    Args:
        plan: 本轮理解契约。
        question: 用户原问（写入 user_ask）。
    """
    from core.apps.digital_human.service.answer_chain import AskSpec

    q = (question or "").strip()
    interpreted = (plan.interpreted_ask or q).strip()[:200]
    spec = AskSpec(
        ask_type=plan.ask_type if plan.ask_type in _ASK_TYPES else "other",
        user_ask=q[:200],
        interpreted_ask=interpreted,
        evidence_focus=list(plan.evidence_focus or []),
        need_domain_schema=bool(
            plan.need_knowledge and plan.ask_type in ("fields", "concept")
        ),
        need_page_facts=bool(plan.need_screen or plan.ask_type in (
            "howto",
            "next_step",
            "status",
            "fields",
        )),
        must_cover_hints=list(plan.evidence_focus or [])[:8],
    )
    if not spec.must_cover_hints:
        if spec.ask_type == "fields":
            spec.must_cover_hints = ["字段", "必填", "表头"]
        elif spec.ask_type == "next_step":
            spec.must_cover_hints = ["下一步", "继续", "先"]
    return spec


def turn_plan_to_lookup(plan: ConsultTurnPlan):
    """投影为 LookupPlan（灌证 / hint 复用）。

    Args:
        plan: 本轮理解契约。
    """
    from core.apps.digital_human.service.lookup_plan import plan_from_source_ids

    return plan_from_source_ids(
        plan.sources,
        reason=plan.reason or "consult_turn_plan",
        fallback=plan.fallback,
        raw_model=plan.raw_model,
    )


def format_clarify_from_turn_plan(plan: ConsultTurnPlan) -> str:
    """ask 时排成用户可见追问。

    Args:
        plan: action=ask 的计划。
    """
    from core.apps.digital_human.service.consult_clarify import format_clarify_reply
    from core.apps.digital_human.service.consult_clarify import ClarifyDecision

    return format_clarify_reply(
        ClarifyDecision(
            action="ask",
            question=plan.question,
            options=list(plan.options or []),
            reason=plan.reason,
        )
    )


def _build_prompt(
    question: str,
    *,
    dialogue: str,
    page_summary: str,
    catalog: str,
    field_catalog: str = "",
) -> str:
    """组装合并理解 prompt（含 QuestionFrame）；正文经 prompt_loader。

    Args:
        question: 用户本句。
        dialogue: 本会话刚才。
        page_summary: 本页短摘。
        catalog: 权威源闭集说明。
        field_catalog: 可勾选字段标签串。
    """
    from core.harness.utils.prompt_loader import _sync_resolve

    dlg = (dialogue or "").strip()[:1800] or "(无)"
    page = (page_summary or "").strip()[:700] or "(无)"
    fields_block = (field_catalog or "").strip() or "(本页短摘无字段标签)"
    last_was_clarify = _CLARIFY_PREFIX in dlg[-400:]
    follow = (
        "上一轮助手已在追问，本句更可能是用户在回答；除非仍完全对不上，否则 action=proceed。\n"
        if last_was_clarify
        else ""
    )
    return _sync_resolve(
        "dh-consult-turn-plan",
        follow=follow,
        catalog=catalog or "",
        fields_block=fields_block,
        question=(question or "")[:500],
        dialogue=dlg,
        page=page,
    )


def _page_summary_for_understanding(question: str, page_data: str, page_summary: str = "") -> str:
    """理解用短摘：优先带问句的 pageData 摘，保住契约字段供勾选 focus。

    Args:
        question: 用户问句。
        page_data: 原始 pageData。
        page_summary: 调用方已有短摘。
    """
    if (page_summary or "").strip():
        return (page_summary or "").strip()[:700]
    raw = (page_data or "").strip()
    if not raw:
        return ""
    try:
        from core.apps.digital_human.service.evidence_excerpt import (
            format_page_data_excerpt,
        )

        return format_page_data_excerpt(raw, max_chars=700, question=question)
    except Exception:
        logger.debug("format_page_data_excerpt for turn_plan failed", exc_info=True)
        from core.apps.digital_human.service.lookup_plan import summarize_page_for_lookup

        return summarize_page_for_lookup(page_data)


def _plan_with_frame(
    *,
    action: str = "proceed",
    ask_type: str,
    need_screen: bool,
    sources: List[str],
    reason: str,
    question: str,
    page_summary: str,
    need_knowledge: bool = False,
) -> ConsultTurnPlan:
    """短路路径也带默认 QuestionFrame，避免只有 ask_type。"""
    frame = _sanitize_question_frame(
        {},
        question=question,
        ask_type=ask_type,
        allowed_labels=_labels_from_page_text(page_summary),
    )
    return ConsultTurnPlan(
        action=action,
        ask_type=ask_type,
        need_screen=need_screen,
        need_knowledge=need_knowledge,
        sources=sources[:4],
        interpreted_ask=frame["interpreted_ask"],
        evidence_focus=list(frame["evidence_focus"]),
        reason=reason[:160],
        fallback=False,
    )


async def decide_consult_turn_plan(
    question: str,
    *,
    dialogue: str = "",
    page_data: str = "",
    page_summary: str = "",
    llm_generate: Any = None,
    session_id: str = "",
) -> ConsultTurnPlan:
    """一轮产出澄清+选源+QuestionFrame；失败规则降级 proceed。

    Args:
        question: 用户本句。
        dialogue: 本会话刚才。
        page_data: 本轮 pageData（降级/定向用）。
        page_summary: 页短摘（可空则按问句从 page_data 压）。
        llm_generate: 测试可注入。
        session_id: 会话 ID（走 MemoryManager/PromptAssembler 标准链）。
    """
    from core.apps.digital_human.service.lookup_plan import catalog_prompt_block

    q = (question or "").strip()
    if not q:
        return ConsultTurnPlan(
            action="ask",
            question="你想问哪一件？可以说当前页怎么用，或平台里某个概念。",
            options=["当前页怎么操作", "平台概念/能力", "我换个说法"],
            ask_type="other",
            need_screen=True,
            sources=["page_data", "page_dom"],
            interpreted_ask="",
            reason="empty_question",
        )

    summary = _page_summary_for_understanding(q, page_data, page_summary)

    if not consult_turn_plan_enabled():
        return _fallback_plan(
            q, page_data, reason="turn_plan_disabled", page_summary=summary
        )

    # 画面定向 / 诊断待确认：跳过 LLM，固定画面源（仍带 QuestionFrame）
    try:
        from core.apps.digital_human.service.page_guides import (
            _asks_diagnosis_pending,
            _parse_fields,
            is_screen_howto_question,
            is_where_am_i_question,
        )
        from core.apps.digital_human.service.platform_status_brief import (
            asks_menu_navigation,
        )

        # 为什么：跨页「在哪里创建」优先菜单简报，禁止被本屏 howto 短路吃掉
        if asks_menu_navigation(q):
            return _plan_with_frame(
                ask_type="howto",
                need_screen=False,
                sources=["brief", "page_data"],
                reason="menu_navigation_brief",
                question=q,
                page_summary=summary,
            )

        _fields = _parse_fields(summary)
        if _asks_diagnosis_pending(q, fields=_fields, raw=summary):
            return _plan_with_frame(
                ask_type="status",
                need_screen=True,
                sources=["page_data", "page_dom"],
                reason="diagnosis_pending_guide",
                question=q,
                page_summary=summary,
            )
        if summary and (
            is_screen_howto_question(q) or is_where_am_i_question(q)
        ):
            return _plan_with_frame(
                ask_type="howto",
                need_screen=True,
                sources=["page_dom", "page_data"],
                reason="screen_orientation_with_page",
                question=q,
                page_summary=summary,
            )
    except Exception:
        logger.debug("turn_plan orientation short-circuit failed", exc_info=True)

    labels = _labels_from_page_text(summary)
    field_catalog = "、".join(labels[:24]) if labels else ""
    catalog = catalog_prompt_block()
    prompt = _build_prompt(
        q,
        dialogue=dialogue,
        page_summary=summary,
        catalog=catalog,
        field_catalog=field_catalog,
    )
    try:
        if llm_generate is None:
            from core.api.core_facade import best_model_for_purpose, sys_llm_generate

            model_name = best_model_for_purpose("clarify")
            if not model_name:
                return _fallback_plan(
                    q, page_data, reason="no_clarify_model", page_summary=summary
                )
            result = await sys_llm_generate(
                None,
                [{"role": "user", "content": prompt}],
                model_name=model_name,
                temperature=0.0,
                max_tokens=420,
                purpose="clarify",
                session_id=(session_id or "").strip() or None,
                trace_context={"skip_claude_md": True, "purpose": "clarify"},
            )
        else:
            result = await llm_generate(prompt)

        content = (
            result.get("content", "")
            if isinstance(result, dict)
            else str(getattr(result, "content", "") or result)
        )
        return parse_turn_plan_response(
            str(content or ""),
            question=q,
            page_data=page_data,
            page_summary=summary,
        )
    except Exception as e:
        logger.warning("decide_consult_turn_plan failed: %s", e)
        return _fallback_plan(
            q,
            page_data,
            reason=f"llm_error:{str(e)[:80]}",
            page_summary=summary,
        )
