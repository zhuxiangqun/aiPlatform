"""页面 consultantGuides 通用匹配：问句 + 本轮 pageData → 确定性拼答。

不管 FDE/评测专名；when/about/exclude 由页面声明。管线只调用本函数。

协议扩展 ``intent``（配置驱动，非业务特判）：
- ``intent: "next_step"``：用内置「下一步」意图线索匹配，``answer_from`` 应指向
  页面已算好的 ``*下一步`` 实况字段；未声明时自动取标签以「下一步」结尾的字段。
  页面不必再为「已上传 / 已载入 / 文件」穷举 when/about。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger("aiplat.apps.digital_human.page_guides")

_GUIDE_KEYS = ("页面答法包", "consultantGuides", "consultantguides")

# 意图线索：只认粗意图，不认业务实体词（上传/计划/域…由页面 answer_from 实况表达）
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


def try_answer_from_page_guides(question: str, page_data: str = "") -> Optional[str]:
    """若本轮 pageData 声明了 guides 且问句命中，返回拼好的答；否则 None。

    Args:
        question: 用户问句。
        page_data: 前端 pageDataToText 文本。
    """
    q = (question or "").strip()
    if not q:
        return None
    fields = _parse_fields(page_data or "")
    guides = _extract_guides(page_data or "", fields)
    if not guides:
        return None
    for g in guides:
        if not isinstance(g, dict):
            continue
        if _guide_matches(q, g):
            ans = _compose(fields, g)
            if ans:
                return ans
    return None


def _parse_fields(page_data: str) -> Dict[str, str]:
    from core.apps.digital_human.service.platform_status_brief import _parse_page_data_fields

    return _parse_page_data_fields(page_data)


def _extract_guides(raw: str, fields: Dict[str, str]) -> List[Dict[str, Any]]:
    blob = ""
    for k in _GUIDE_KEYS:
        if fields.get(k):
            blob = fields[k]
            break
    if not blob:
        m = re.search(r"consultantGuides\s*[:=]\s*(\[.*\])", raw, re.S)
        if m:
            blob = m.group(1)
    if not blob:
        return []
    blob = blob.strip()
    if blob.endswith("…"):
        blob = blob[:-1]
    try:
        data = json.loads(blob)
    except Exception:
        logger.debug("consultantGuides json parse failed", exc_info=True)
        return []
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    return []


def _has_any(text: str, keys: Any) -> bool:
    if not keys:
        return True
    return any(str(k) and str(k) in text for k in keys)


def _guide_matches(question: str, guide: Dict[str, Any]) -> bool:
    exclude = guide.get("exclude_when") or []
    if exclude and _has_any(question, exclude):
        return False

    intent = str(guide.get("intent") or "").strip()
    if intent:
        cues = _INTENT_CUES.get(intent)
        if not cues:
            return False
        return _has_any(question, cues)

    about = guide.get("about") or []
    if about and not _has_any(question, about):
        return False
    require_about = guide.get("require_about") or []
    if require_about and not _has_any(question, require_about):
        return False
    require_any = guide.get("require_any") or []
    if require_any and not _has_any(question, require_any):
        return False
    when = guide.get("when") or []
    if when and not _has_any(question, when):
        return False
    # 至少 when 或 require_any 之一，避免空规则全命中
    if not when and not require_any:
        return False
    return True


def _field_any(fields: Dict[str, str], *keys: str) -> str:
    lower = {k.lower(): v for k, v in fields.items()}
    for k in keys:
        v = str(fields.get(k) or lower.get(k.lower()) or "").strip()
        if v:
            return v
    return ""


def _next_step_field_keys(fields: Dict[str, str]) -> List[str]:
    """标签以「下一步」结尾的实况字段（跨页面约定，非业务专名）。"""
    out: List[str] = []
    for k in fields:
        label = str(k).strip()
        if label.endswith("下一步") and label not in _GUIDE_KEYS:
            out.append(label)
    return out


def _answer_keys(fields: Dict[str, str], guide: Dict[str, Any]) -> Sequence[str]:
    keys = [str(k) for k in (guide.get("answer_from") or []) if str(k).strip()]
    if keys:
        return keys
    if str(guide.get("intent") or "").strip() == "next_step":
        return _next_step_field_keys(fields)
    return ()


def _compose(fields: Dict[str, str], guide: Dict[str, Any]) -> str:
    lines: List[str] = []
    name = _field_any(fields, "客户名", "customerName", "customername")
    if name:
        lines.append(f"当前客户「{name}」。")
    for key in _answer_keys(fields, guide):
        val = _field_any(fields, str(key), _camel_to_label_guess(str(key)))
        if val:
            lines.append(val)
    append = str(guide.get("append") or "").strip()
    if append:
        lines.append(append)
    return "\n".join(lines).strip()


def _camel_to_label_guess(key: str) -> str:
    """answer_from 可能是 camelCase；pageData 文本已是中文标签。"""
    return key
