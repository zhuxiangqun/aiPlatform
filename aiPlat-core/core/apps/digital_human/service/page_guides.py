"""答法包 = 平台统一护栏规则；动态内容来自 pageData 与 DOM 地图。

产品定义（2026-12）：答法包不是每页 consultantGuides 数组。

统一规则：
1. **下一步**：问句命中 next_step 线索 → 念本页标签以「下一步」结尾的字段
2. **去向**：问「去哪里/去向」→ 念「本屏首选去向」类字段
3. **害操作（删/清）**：问句命中删清线索 → 指 DOM 地图中含清除/删除等字样的按钮
4. 「怎么操作/看不懂」→ **不定稿**（返回 None）
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("aiplat.apps.digital_human.page_guides")

_INTENT_CUES: Dict[str, Tuple[str, ...]] = {
    "next_step": (
        "下一步",
        "下面怎么",
        "下面应该",
        "下面要",
        "下面该",
        "接下来",
        "然后怎么",
        "然后做",
        "然后呢",
    ),
}

_WHERE_CUES: Tuple[str, ...] = (
    "去哪里",
    "去哪",
    "应该去",
    "去向",
    "为好",
)

_WHERE_FIELDS: Tuple[str, ...] = (
    "本屏首选去向",
    "首选去向",
    "planPrimaryAction",
)

_HARM_CUES: Tuple[str, ...] = (
    "删除",
    "清除",
    "删掉",
    "去掉",
    "移除",
    "清空",
)

_HARM_BUTTON_HINTS: Tuple[str, ...] = (
    "清除",
    "删除",
    "删掉",
    "移除",
    "清空",
)

_SCREEN_HOWTO_CUES: Tuple[str, ...] = (
    "怎么操作",
    "如何操作",
    "怎样操作",
    "看不懂",
    "画面内容",
    "这个画面怎么",
    "当前画面怎么",
    "这页怎么用",
    "这个页面怎么",
    "本页怎么用",
    "画面怎么用",
    "解释一下这个画面",
    "解释下这个画面",
    "教我用这",
    "不会用这",
)


def is_screen_howto_question(question: str) -> bool:
    """是否在问「看懂/操作当前画面」（应走实况+文档推理，不定稿背稿）。

    Args:
        question: 用户问句。
    """
    q = (question or "").strip()
    if not q:
        return False
    if any(c in q for c in _SCREEN_HOWTO_CUES):
        return True
    if ("怎么用" in q or "如何用" in q or "怎样用" in q) and any(
        x in q for x in ("画面", "这页", "本页", "这个页", "当前页")
    ):
        return True
    if ("怎么填" in q or "怎么配" in q) and any(
        x in q for x in ("画面", "这页", "本页", "这个页")
    ):
        return True
    return False


def _has_any(text: str, keys: Any) -> bool:
    if not keys:
        return True
    return any(str(k) and str(k) in text for k in keys)


def try_answer_from_page_guides(question: str, page_data: str = "") -> Optional[str]:
    """平台统一答法规则；命中则定稿，否则 None。

    Args:
        question: 用户问句。
        page_data: 本轮顾问 payload（含页面地图JSON + pageData 文本）。
    """
    q = (question or "").strip()
    if not q:
        return None

    if is_screen_howto_question(q) and not _has_any(q, _INTENT_CUES["next_step"]):
        if not _has_any(q, _WHERE_CUES) and not _has_any(q, _HARM_CUES):
            return None

    fields = _parse_fields(page_data or "")
    raw = page_data or ""

    if _has_any(q, _INTENT_CUES["next_step"]) and not _has_any(q, _HARM_CUES):
        ans = _compose_next_step(fields)
        if ans:
            return ans

    if _has_any(q, _WHERE_CUES):
        ans = _compose_where_to_go(fields)
        if ans:
            return ans

    if _has_any(q, _HARM_CUES):
        ans = _compose_harm_from_dom(q, raw, fields)
        if ans:
            return ans

    return None


def _compose_next_step(fields: Dict[str, str]) -> str:
    """拼「下一步」定稿：客户名（若有）+ *下一步字段。"""
    lines: List[str] = []
    name = _field_any(fields, "客户名", "customerName", "customername")
    if name:
        lines.append(f"当前客户「{name}」。")
    keys = _next_step_field_keys(fields)
    found = False
    for key in keys:
        val = _field_any(fields, key)
        if val:
            lines.append(val)
            found = True
    if not found:
        return ""
    lines.append("只按本页「*下一步」实况；勿脑补全站链路。")
    return "\n".join(lines).strip()


def _compose_where_to_go(fields: Dict[str, str]) -> str:
    """拼去向定稿：优先本屏首选去向。"""
    for key in _WHERE_FIELDS:
        val = _field_any(fields, key)
        if val:
            name = _field_any(fields, "客户名", "customerName", "customername")
            head = f"当前客户「{name}」。\n" if name else ""
            return f"{head}{val}\n有「本屏首选去向」只推那一条。".strip()
    return ""


def _compose_harm_from_dom(question: str, raw: str, fields: Dict[str, str]) -> str:
    """害操作：只指本轮地图里可见的清除/删除类按钮。

    Args:
        question: 问句（保留扩展）。
        raw: 含页面地图JSON 的原文。
        fields: 已解析 pageData。
    """
    _ = question
    labels = _map_button_labels(raw)
    hits = [lb for lb in labels if any(h in lb for h in _HARM_BUTTON_HINTS)]
    if not hits:
        return ""
    seen = set()
    uniq: List[str] = []
    for lb in hits:
        if lb in seen:
            continue
        seen.add(lb)
        uniq.append(lb)
    name = _field_any(fields, "客户名", "customerName", "customername")
    lines: List[str] = []
    if name:
        lines.append(f"当前客户「{name}」。")
    lines.append(
        "本轮地图可见：" + "、".join(f"「{x}」" for x in uniq[:6]) + "。点对应按钮即可。"
    )
    lines.append("勿只说「可以删」却不指控件；地图未见则说明未见，勿编入口。")
    return "\n".join(lines)


def _map_button_labels(raw: str) -> List[str]:
    """从页面地图JSON / 「顶栏按钮」「按钮」行抽取按钮文案。"""
    out: List[str] = []
    m = re.search(r"页面地图JSON\s*:\s*(\{.*?\})(?:\n|$)", raw, re.DOTALL)
    if m:
        try:
            data = json.loads(m.group(1))
            for b in data.get("buttons") or []:
                if isinstance(b, dict):
                    lb = str(b.get("label") or "").strip()
                    if lb:
                        out.append(lb)
                elif b:
                    out.append(str(b).strip())
        except Exception:
            logger.debug("page map json parse failed", exc_info=True)
    for line_prefix in ("顶栏按钮:", "顶栏按钮：", "按钮:", "按钮：", "弹窗按钮:", "弹窗按钮："):
        idx = raw.find(line_prefix)
        if idx < 0:
            continue
        rest = raw[idx + len(line_prefix) :].split("\n", 1)[0]
        for part in re.split(r"[、,，/|]", rest):
            t = part.strip()
            if t:
                out.append(t)
    return out


def _parse_fields(page_data: str) -> Dict[str, str]:
    from core.apps.digital_human.service.platform_status_brief import _parse_page_data_fields

    return _parse_page_data_fields(page_data)


def _field_any(fields: Dict[str, str], *keys: str) -> str:
    lower = {k.lower(): v for k, v in fields.items()}
    for k in keys:
        v = str(fields.get(k) or lower.get(k.lower()) or "").strip()
        if v:
            return v
    return ""


def _next_step_field_keys(fields: Dict[str, str]) -> List[str]:
    """标签以「下一步」结尾的实况字段（跨页面约定）。"""
    out: List[str] = []
    for k in fields:
        label = str(k).strip()
        if label.endswith("下一步"):
            out.append(label)
    return out
