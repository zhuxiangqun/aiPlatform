"""小朱一轮理解契约：澄清 + 选源 + 粗意图同一次 LLM。

非目标：不替代 Agent 定稿；不开放 CRAG；不让模型自造源 id。
入口：``decide_consult_turn_plan`` / ``parse_turn_plan_response`` / ``turn_plan_to_ask_spec``。
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_ASK_TYPES = frozenset(
    {"howto", "next_step", "status", "fields", "concept", "other"}
)
_MAX_OPTIONS = 4
_MAX_QUESTION = 160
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
    reason: str = ""
    fallback: bool = False
    raw_model: str = ""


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
) -> ConsultTurnPlan:
    """LLM 失败时：规则粗意图 + 默认选源。"""
    from core.apps.digital_human.service.answer_chain import understand_ask
    from core.apps.digital_human.service.lookup_plan import default_lookup_plan

    spec = understand_ask(question, page_data)
    lookup = default_lookup_plan(reason=reason)
    need_screen = bool(
        spec.need_page_facts
        or spec.ask_type in ("howto", "next_step", "status", "fields")
    )
    need_knowledge = bool(
        spec.need_domain_schema or spec.ask_type in ("fields", "concept")
    )
    sources = list(lookup.sources or [])
    if need_screen and "page_dom" not in sources and "page_data" not in sources:
        sources = ["page_dom", "page_data"] + [
            s for s in sources if s not in ("page_dom", "page_data")
        ]
    return ConsultTurnPlan(
        action="proceed",
        ask_type=spec.ask_type or "other",
        need_screen=need_screen,
        need_knowledge=need_knowledge,
        sources=sources[:4],
        reason=reason[:160],
        fallback=True,
    )


def parse_turn_plan_response(
    raw: str,
    *,
    question: str = "",
    page_data: str = "",
) -> ConsultTurnPlan:
    """解析合并理解 JSON；非法则规则降级。

    Args:
        raw: 模型原文。
        question: 用户问句（降级用）。
        page_data: pageData（降级用）。
    """
    from core.apps.digital_human.service.lookup_plan import (
        plan_from_source_ids,
        validate_sources,
    )

    data = _extract_json_obj(raw) or {}
    if not data:
        return _fallback_plan(question, page_data, reason="llm_json_parse_failed")

    action = str(data.get("action") or "").strip().lower()
    if action in ("clarify", "ask_user"):
        action = "ask"
    if action != "ask":
        action = "proceed"

    ask_type = str(data.get("ask_type") or "other").strip().lower()
    if ask_type not in _ASK_TYPES:
        ask_type = "other"

    need_screen = bool(data.get("need_screen"))
    need_knowledge = bool(data.get("need_knowledge"))
    if ask_type in ("howto", "next_step", "status"):
        need_screen = True
    if ask_type in ("fields", "concept"):
        need_knowledge = True

    srcs_raw = data.get("sources") if isinstance(data.get("sources"), list) else []
    sources = validate_sources([str(x) for x in srcs_raw])
    if not sources:
        sources = list(
            plan_from_source_ids(
                ["page_data", "page_dom"] if need_screen else ["page_data", "brief"],
                reason="turn_plan_empty_sources",
            ).sources
        )
    if need_screen and "page_dom" not in sources and "page_data" not in sources:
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
        return _fallback_plan(question, page_data, reason="ask_without_question")

    return ConsultTurnPlan(
        action=action,
        question=q_ask[:_MAX_QUESTION],
        options=options,
        ask_type=ask_type,
        need_screen=need_screen,
        need_knowledge=need_knowledge,
        sources=list(sources)[:4],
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
    spec = AskSpec(
        ask_type=plan.ask_type if plan.ask_type in _ASK_TYPES else "other",
        user_ask=q[:200],
        need_domain_schema=bool(
            plan.need_knowledge and plan.ask_type in ("fields", "concept")
        ),
        need_page_facts=bool(plan.need_screen or plan.ask_type in (
            "howto",
            "next_step",
            "status",
            "fields",
        )),
    )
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


def _build_prompt(question: str, *, dialogue: str, page_summary: str, catalog: str) -> str:
    """组装合并理解 prompt。"""
    dlg = (dialogue or "").strip()[:1800] or "(无)"
    page = (page_summary or "").strip()[:400] or "(无)"
    last_was_clarify = _CLARIFY_PREFIX in dlg[-400:]
    follow = (
        "上一轮助手已在追问，本句更可能是用户在回答；除非仍完全对不上，否则 action=proceed。\n"
        if last_was_clarify
        else ""
    )
    return (
        "你是管理端顾问「小朱」的理解闸。一次完成：能否作答、粗意图、本轮权威源。\n"
        "禁止用关键词表扫描；读懂问句与会话再判。\n"
        f"{follow}"
        "该追问：指代不明、互斥目标、过短无法判断。\n"
        "不该追问：能结合本页/会话作答；问候；用户在答上一轮选项；"
        "本页短摘非空且问「在哪个画面/怎么用」→ 默认当前页，action=proceed。\n"
        "画面进度/下一步/点哪里：need_screen=true，sources 优先 page_dom+page_data，"
        "勿为凑数选 brief；勿只靠顶栏按钮当下一步。\n"
        "词义/机制/能力登记：need_knowledge=true，选 capabilities/domain_yaml/"
        "code_graph/capability_graph 等；机制题禁止用 wiki_controlled 当现行实现。\n"
        "平台库存/待审批：可选 brief。\n"
        '只输出 JSON：{"action":"ask|proceed","question":"追问",'
        '"options":["短选项"],"ask_type":"howto|next_step|status|fields|concept|other",'
        '"need_screen":true|false,"need_knowledge":true|false,'
        '"sources":["id",...],"reason":"内部一句"}\n'
        "ask 时 question 必填；sources 1~4 个且必须在闭集内；禁止其它文字。\n\n"
        f"{catalog}\n\n"
        f"用户本句: {question[:500]}\n"
        f"本会话刚才:\n{dlg}\n"
        f"本页短摘:\n{page}\n"
    )


async def decide_consult_turn_plan(
    question: str,
    *,
    dialogue: str = "",
    page_data: str = "",
    page_summary: str = "",
    llm_generate: Any = None,
) -> ConsultTurnPlan:
    """一轮产出澄清+选源+粗意图；失败规则降级 proceed。

    Args:
        question: 用户本句。
        dialogue: 本会话刚才。
        page_data: 本轮 pageData（降级/定向用）。
        page_summary: 页短摘（可空则从 page_data 压）。
        llm_generate: 测试可注入。
    """
    from core.apps.digital_human.service.lookup_plan import (
        catalog_prompt_block,
        summarize_page_for_lookup,
    )

    q = (question or "").strip()
    if not q:
        return ConsultTurnPlan(
            action="ask",
            question="你想问哪一件？可以说当前页怎么用，或平台里某个概念。",
            options=["当前页怎么操作", "平台概念/能力", "我换个说法"],
            ask_type="other",
            need_screen=True,
            sources=["page_data", "page_dom"],
            reason="empty_question",
        )

    if not consult_turn_plan_enabled():
        return _fallback_plan(q, page_data, reason="turn_plan_disabled")

    # 画面定向 / 诊断待确认：跳过 LLM，固定画面源（与旧 clarify 短路对齐）
    try:
        from core.apps.digital_human.service.page_guides import (
            _asks_diagnosis_pending,
            _parse_fields,
            is_screen_howto_question,
            is_where_am_i_question,
        )

        summary = (page_summary or "").strip() or summarize_page_for_lookup(page_data)
        _fields = _parse_fields(summary)
        if _asks_diagnosis_pending(q, fields=_fields, raw=summary):
            return ConsultTurnPlan(
                action="proceed",
                ask_type="status",
                need_screen=True,
                sources=["page_data", "page_dom"],
                reason="diagnosis_pending_guide",
            )
        if summary and (
            is_screen_howto_question(q) or is_where_am_i_question(q)
        ):
            return ConsultTurnPlan(
                action="proceed",
                ask_type="howto",
                need_screen=True,
                sources=["page_dom", "page_data"],
                reason="screen_orientation_with_page",
            )
    except Exception:
        logger.debug("turn_plan orientation short-circuit failed", exc_info=True)
        summary = (page_summary or "").strip() or summarize_page_for_lookup(
            page_data
        )

    if not (page_summary or "").strip():
        summary = summarize_page_for_lookup(page_data)
    else:
        summary = page_summary

    catalog = catalog_prompt_block()
    prompt = _build_prompt(q, dialogue=dialogue, page_summary=summary, catalog=catalog)
    try:
        if llm_generate is None:
            from core.api.core_facade import best_model_for_purpose, sys_llm_generate

            model_name = best_model_for_purpose("clarify")
            if not model_name:
                return _fallback_plan(q, page_data, reason="no_clarify_model")
            result = await sys_llm_generate(
                None,
                [{"role": "user", "content": prompt}],
                model_name=model_name,
                temperature=0.0,
                max_tokens=320,
                purpose="clarify",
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
            str(content or ""), question=q, page_data=page_data
        )
    except Exception as e:
        logger.warning("decide_consult_turn_plan failed: %s", e)
        return _fallback_plan(q, page_data, reason=f"llm_error:{str(e)[:80]}")
