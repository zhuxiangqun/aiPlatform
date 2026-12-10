"""页面 consultantGuides 通用匹配：问句 + 本轮 pageData → 确定性拼答。

不管 FDE/评测专名；when/about/exclude 由页面声明。管线只调用本函数。

协议扩展 ``intent``（配置驱动，非业务特判）：
- ``intent: "next_step"``：用内置「下一步」意图线索匹配，``answer_from`` 应指向
  页面已算好的 ``*下一步`` 实况字段；未声明时自动取标签以「下一步」结尾的字段。
  页面不必再为「已上传 / 已载入 / 文件」穷举 when/about。
- ``hard: true`` / ``short_circuit: true``：错答会害操作时强制定稿短路。
- 「看懂/怎么操作当前画面」默认**不**短路：交给简报+可见控件+文档再推理；
  除非该条声明 hard / intent=next_step。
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

# 「看画面再推理」类问句：禁止用过时操作口令短路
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


def _guide_may_short_circuit(guide: Dict[str, Any], question: str) -> bool:
    """该答法条是否允许短路定稿（对齐产品定义：答法包=护栏，不是替身）。

    仅 ``intent=next_step`` 或显式 ``hard``/``short_circuit`` 可定稿；
    其余问句（含怎么操作/看不懂）走画面实况 + 文档 + LLM。

    Args:
        guide: 单条 guide。
        question: 用户问句（保留参数供调用方统一签名）。
    """
    _ = question  # 协议保留；hard 判定不依赖问句关键词
    intent = str(guide.get("intent") or "").strip()
    if intent == "next_step":
        return True
    if guide.get("hard") is True or guide.get("short_circuit") is True:
        return True
    return False


def try_answer_from_page_guides(question: str, page_data: str = "") -> Optional[str]:
    """若 guides 命中且允许短路，返回拼好的答；否则 None（交给简报+LLM）。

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
        if not _guide_matches(q, g):
            continue
        if not _guide_may_short_circuit(g, q):
            continue
        ans = _compose(fields, g)
        if ans:
            return ans
    return None


def _parse_fields(page_data: str) -> Dict[str, str]:
    from core.apps.digital_human.service.platform_status_brief import _parse_page_data_fields

    return _parse_page_data_fields(page_data)


def _balanced_json_array(raw: str, start: int) -> str:
    """从 ``start``（须为 ``[``）起按括号/字符串状态切出完整 JSON 数组。

    为什么：pageDataToText 用中文分号 ``；`` 拼字段，答法包 append 里常有 ``；``，
    按 ``；`` 切字段会把 JSON 截断；必须从原文按括号平衡提取。
    """
    if start < 0 or start >= len(raw) or raw[start] != "[":
        return ""
    depth = 0
    in_str = False
    esc = False
    for j in range(start, len(raw)):
        c = raw[j]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return raw[start : j + 1]
    return ""


def _extract_guides_blob_from_raw(raw: str) -> str:
    """从 pageData 原文按标签定位答法包 JSON（优先于字段切分）。"""
    for label in _GUIDE_KEYS:
        for sep in (":", "："):
            for needle in (f"{label}{sep}", f"{label} {sep}"):
                idx = raw.find(needle)
                if idx < 0:
                    continue
                i = idx + len(needle)
                while i < len(raw) and raw[i].isspace():
                    i += 1
                blob = _balanced_json_array(raw, i)
                if blob:
                    return blob
    return ""


def _extract_guides(raw: str, fields: Dict[str, str]) -> List[Dict[str, Any]]:
    # 先从原文按括号平衡取 JSON，避免 append 内「；」拆坏 fields 切分
    blob = _extract_guides_blob_from_raw(raw or "")
    if not blob:
        for k in _GUIDE_KEYS:
            if fields.get(k):
                blob = fields[k]
                break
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
        body = "\n".join(lines)
        # answer_from 已是 howto SSOT 时，跳过整段复读（含旧「正解：」+全文）
        if append.startswith("正解："):
            core = append[len("正解：") :].strip()
            if core and core in body:
                append = ""
            elif body and core.startswith(body[: min(40, len(body))]):
                append = ""
        elif append in body:
            append = ""
        if append:
            lines.append(append)
    return "\n".join(lines).strip()


def _camel_to_label_guess(key: str) -> str:
    """answer_from 可能是 camelCase；pageData 文本已是中文标签。"""
    return key
