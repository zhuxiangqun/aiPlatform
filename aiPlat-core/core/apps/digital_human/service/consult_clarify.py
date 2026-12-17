"""小朱出答前澄清门：听不懂先追问，不瞎猜。

交互形态对齐应用工厂 / FDE 对话：LLM 返回 ask|proceed + 一句问 + 选项。
不复用 grilling 固定维度、不复用 FDE 客户字段抽取、不碰词表判意图。
入口：``decide_consult_clarify`` / ``format_clarify_reply``。
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_CLARIFY_PREFIX = "请先确认一件事："
_MAX_OPTIONS = 4
_MAX_QUESTION = 160


@dataclass
class ClarifyDecision:
    """澄清裁决。

    Attributes:
        action: ask=先追问；proceed=继续取证作答。
        question: 追问正文。
        options: 可选短选项（可点选）。
        reason: 模型一句理由（不展示给用户）。
    """

    action: str = "proceed"
    question: str = ""
    options: List[str] = field(default_factory=list)
    reason: str = ""


def consult_clarify_enabled() -> bool:
    """是否启用出答前澄清。pytest 未显式开则关，避免假 Agent 被短路。

    Returns:
        生产默认开；``AIPLAT_XIAOZHU_CLARIFY=0`` 关。
    """
    raw = str(os.environ.get("AIPLAT_XIAOZHU_CLARIFY") or "1").strip().lower()
    if os.environ.get("PYTEST_CURRENT_TEST") and "AIPLAT_XIAOZHU_CLARIFY" not in os.environ:
        return False
    return raw not in ("0", "false", "off")


def proceed_decision(*, reason: str = "") -> ClarifyDecision:
    """继续作答的空裁决。

    Args:
        reason: 内部理由。
    """
    return ClarifyDecision(action="proceed", reason=reason[:160])


def format_clarify_reply(decision: ClarifyDecision) -> str:
    """把裁决排成用户可见短文（含编号选项）。

    Args:
        decision: 澄清裁决。
    """
    q = (decision.question or "").strip() or "你刚才说的，我还没听准。"
    lines = [f"{_CLARIFY_PREFIX}{q}"]
    opts = [str(o).strip() for o in (decision.options or []) if str(o).strip()][:_MAX_OPTIONS]
    for i, opt in enumerate(opts, start=1):
        lines.append(f"{i}. {opt}")
    lines.append("点上面选项，或直接说你的意思。")
    return "\n".join(lines)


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
        logger.debug("consult_clarify json.loads failed; trying embedded object", exc_info=True)
    start = blob.find("{")
    end = blob.rfind("}")
    if start >= 0 and end > start:
        try:
            data = json.loads(blob[start : end + 1])
            return data if isinstance(data, dict) else None
        except Exception:
            return None
    return None


def parse_clarify_response(raw: str) -> ClarifyDecision:
    """解析澄清 JSON；非法或缺问句则 proceed。

    Args:
        raw: 模型原文。
    """
    data = _extract_json_obj(raw) or {}
    action = str(data.get("action") or "").strip().lower()
    if action in ("clarify", "ask_user"):
        action = "ask"
    if action != "ask":
        return proceed_decision(reason=str(data.get("reason") or "not_ask")[:160])
    question = str(data.get("question") or data.get("reply") or "").strip()
    if not question:
        return proceed_decision(reason="ask_without_question")
    opts_raw = data.get("options") if isinstance(data.get("options"), list) else []
    options = [str(o).strip() for o in opts_raw if str(o).strip()][:_MAX_OPTIONS]
    return ClarifyDecision(
        action="ask",
        question=question[:_MAX_QUESTION],
        options=options,
        reason=str(data.get("reason") or "")[:160],
    )


def _build_prompt(question: str, *, dialogue: str, page_summary: str) -> str:
    """组装澄清判定 prompt。"""
    dlg = (dialogue or "").strip()[:1800] or "(无)"
    page = (page_summary or "").strip()[:400] or "(无)"
    last_was_clarify = _CLARIFY_PREFIX in dlg[-400:]
    follow = (
        "上一轮助手已在追问，本句更可能是用户在回答；除非仍完全对不上，否则 action=proceed。\n"
        if last_was_clarify
        else ""
    )
    return (
        "你是管理端顾问「小朱」的理解闸。只判断：当前问句是否已经能取证作答，"
        "还是指代不明/意图两可、答了会答错。\n"
        "禁止用关键词表扫描；读懂问句与会话再判。\n"
        "工厂 grilling / FDE 客户画像维度不要套到这里。\n"
        f"{follow}"
        "该追问的例子：指代「这个/那个」但会话与本页都对不上；一句话里两个互斥目标；"
        "过短且无法判断要看页、要操作还是要概念。\n"
        "不该追问：能结合本页/会话作答的操作或概念；问候；用户在回答上一轮选项；"
        "已足够具体的平台事实题；"
        "本页短摘非空且问句在问「我在哪个画面/这个画面怎么用」——默认指当前打开页，"
        "禁止把会话里出现过的其它功能名（如智能澄清）当成互斥选项来追问。\n"
        '只输出 JSON：{"action":"ask|proceed","question":"一句白话追问",'
        '"options":["短选项",...],"reason":"内部一句"}\n'
        "ask 时 question 必填；options 最多 4 个，最后一个可以是「我换个说法」。\n"
        "proceed 时 question/options 可空。禁止其它文字。\n\n"
        f"用户本句: {question[:500]}\n"
        f"本会话刚才:\n{dlg}\n"
        f"本页短摘:\n{page}\n"
    )


async def decide_consult_clarify(
    question: str,
    *,
    dialogue: str = "",
    page_summary: str = "",
    llm_generate: Any = None,
) -> ClarifyDecision:
    """听不懂则 ask，否则 proceed。失败默认 proceed（不挡出答）。

    Args:
        question: 用户本句。
        dialogue: 本会话刚才（可空）。
        page_summary: 本页短摘（可空）。
        llm_generate: 测试可注入；默认 facade sys_llm_generate。
    """
    q = (question or "").strip()
    if not q:
        return ClarifyDecision(
            action="ask",
            question="你想问哪一件？可以说当前页怎么用，或平台里某个概念。",
            options=["当前页怎么操作", "平台概念/能力", "我换个说法"],
            reason="empty_question",
        )
    if not consult_clarify_enabled():
        return proceed_decision(reason="disabled")

    # 为什么：本页已有诊断待确认实况时由 page_guides 定稿；再澄清会串到表单空字段
    try:
        from core.apps.digital_human.service.page_guides import (
            _asks_diagnosis_pending,
            _parse_fields,
            is_screen_howto_question,
            is_where_am_i_question,
        )

        _fields = _parse_fields(page_summary or "")
        if _asks_diagnosis_pending(q, fields=_fields, raw=page_summary or ""):
            return proceed_decision(reason="diagnosis_pending_guide")
        # 为什么：画面定向（在哪/怎么用）有本页短摘时默认指当前页，禁止会话互斥追问
        _has_page = bool((page_summary or "").strip())
        if _has_page and (
            is_screen_howto_question(q) or is_where_am_i_question(q)
        ):
            return proceed_decision(reason="screen_orientation_with_page")
    except Exception:
        logger.debug("diagnosis_pending/orientation clarify skip failed", exc_info=True)

    prompt = _build_prompt(q, dialogue=dialogue, page_summary=page_summary)
    try:
        if llm_generate is None:
            from core.api.core_facade import best_model_for_purpose, sys_llm_generate

            model_name = best_model_for_purpose("clarify")
            if not model_name:
                return proceed_decision(reason="no_clarify_model")
            result = await sys_llm_generate(
                None,
                [{"role": "user", "content": prompt}],
                model_name=model_name,
                temperature=0.0,
                max_tokens=220,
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
        return parse_clarify_response(str(content or ""))
    except Exception as e:
        logger.warning("decide_consult_clarify failed: %s", e)
        return proceed_decision(reason=f"llm_error:{str(e)[:80]}")
