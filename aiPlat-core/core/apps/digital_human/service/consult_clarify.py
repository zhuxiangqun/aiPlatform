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
    """组装澄清判定 prompt；正文经 prompt_loader。

    Args:
        question: 用户本句。
        dialogue: 本会话刚才。
        page_summary: 本页短摘。
    """
    from core.harness.utils.prompt_loader import _sync_resolve

    dlg = (dialogue or "").strip()[:1800] or "(无)"
    page = (page_summary or "").strip()[:400] or "(无)"
    last_was_clarify = _CLARIFY_PREFIX in dlg[-400:]
    follow = (
        "上一轮助手已在追问，本句更可能是用户在回答；除非仍完全对不上，否则 action=proceed。\n"
        if last_was_clarify
        else ""
    )
    return _sync_resolve(
        "dh-consult-clarify",
        follow=follow,
        question=(question or "")[:500],
        dialogue=dlg,
        page=page,
    )


async def decide_consult_clarify(
    question: str,
    *,
    dialogue: str = "",
    page_summary: str = "",
    llm_generate: Any = None,
    session_id: str = "",
) -> ClarifyDecision:
    """听不懂则 ask，否则 proceed。失败默认 proceed（不挡出答）。

    Args:
        question: 用户本句。
        dialogue: 本会话刚才（可空）。
        page_summary: 本页短摘（可空）。
        llm_generate: 测试可注入；默认 facade sys_llm_generate。
        session_id: 会话 ID（走 MemoryManager/PromptAssembler 标准链）。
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
        return parse_clarify_response(str(content or ""))
    except Exception as e:
        logger.warning("decide_consult_clarify failed: %s", e)
        return proceed_decision(reason=f"llm_error:{str(e)[:80]}")
