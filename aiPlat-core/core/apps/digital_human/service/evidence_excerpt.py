"""答链共用证据抽取：字段 token / DOM 控件 label / pageData 白话短摘。

非目标：不做问句意图分类；不维护中文口癖表。
入口：``extract_field_tokens`` / ``extract_dom_labels`` /
``format_dom_excerpt`` / ``format_page_data_excerpt``。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence

_IDENT_RE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
_SKIP_FIELD_TOKENS = frozenset(
    {
        "object_properties",
        "required_fields",
        "optional_fields",
        "domain_id",
        "reasoning_paths",
    }
)


def extract_field_tokens(evidence: str, *, limit: int = 40) -> List[str]:
    """从证据文本抽出疑似字段标识（snake_case）。

    Args:
        evidence: 证据或 pageData 文本。
        limit: 最多返回条数。
    """
    found = _IDENT_RE.findall(evidence or "")
    out: List[str] = []
    seen = set()
    for t in found:
        if t in seen or t in _SKIP_FIELD_TOKENS:
            continue
        seen.add(t)
        out.append(t)
        if len(out) >= max(1, int(limit)):
            break
    return out


def _resolved_page_map(
    page_data: str = "",
    page_map: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """结构化 DOM 优先，文本仅兼容旧客户端。

    Args:
        page_data: pageData 文本（可含旧版「页面地图JSON」）。
        page_map: context.dom / variables.page_map。
    """
    try:
        from core.apps.digital_human.service.analyze_page import resolve_dom_map
    except Exception:
        return page_map if isinstance(page_map, dict) and page_map else None
    pm, _status = resolve_dom_map(page_map, page_data or "")
    return pm if isinstance(pm, dict) and pm else None


def extract_dom_labels(
    page_data: str,
    *,
    limit: int = 24,
    page_map: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """从结构化 DOM / pageData 抽出可见控件 label。

    Args:
        page_data: 本轮 pageData 文本或含旧地图 JSON。
        limit: 最多返回条数。
        page_map: 结构化 DOM（优先；来自 context.dom）。
    """
    m = _resolved_page_map(page_data, page_map)
    if not isinstance(m, dict):
        return _labels_from_readable(page_data, limit=limit)

    labels: List[str] = []
    seen = set()
    for key in ("buttons", "tabs", "actions"):
        rows = m.get(key)
        if not isinstance(rows, list):
            continue
        for row in rows[:40]:
            if isinstance(row, dict):
                lab = str(
                    row.get("label") or row.get("text") or row.get("name") or ""
                ).strip()
            else:
                lab = str(row or "").strip()
            if not lab or lab in seen:
                continue
            seen.add(lab)
            labels.append(lab)
            if len(labels) >= max(1, int(limit)):
                return labels
    return labels


def _labels_from_readable(page_data: str, *, limit: int = 24) -> List[str]:
    """无结构化地图时，从「顶栏按钮/按钮/页签」行弱解析。"""
    raw = page_data or ""
    labels: List[str] = []
    seen = set()
    for label in ("顶栏按钮:", "按钮:", "页签:"):
        idx = raw.find(label)
        if idx < 0:
            continue
        chunk = raw[idx + len(label) : idx + 200]
        for part in re.split(r"[、,，;/｜|]\s*", chunk):
            lab = part.strip().split()[0] if part.strip() else ""
            lab = lab.strip("。；; ")
            if len(lab) < 2 or lab in seen:
                continue
            seen.add(lab)
            labels.append(lab)
            if len(labels) >= max(1, int(limit)):
                return labels
    return labels


def _question_tokens(question: str) -> List[str]:
    """问句检索钉：拉丁词 + 2–4 字中文片（避免整句当成一个 token）。

    Args:
        question: 用户问句。
    """
    q = question or ""
    out: List[str] = []
    seen = set()

    def _add(tok: str) -> None:
        t = (tok or "").strip()
        if len(t) < 2 or t in seen:
            return
        seen.add(t)
        out.append(t)

    for m in re.findall(r"[A-Za-z][A-Za-z0-9_+.#-]{1,24}", q):
        _add(m)
    for chunk in re.findall(r"[\u4e00-\u9fff]+", q):
        if 2 <= len(chunk) <= 6:
            _add(chunk)
            continue
        for n in (4, 3, 2):
            for i in range(0, max(0, len(chunk) - n + 1)):
                _add(chunk[i : i + n])
                if len(out) >= 48:
                    return out
    return out[:48]


def _score_against_question(text: str, tokens: Sequence[str]) -> int:
    """证据行与问句 token 的命中分。

    Args:
        text: 待打分行。
        tokens: ``_question_tokens`` 结果。
    """
    if not tokens:
        return 0
    blob = (text or "").lower()
    score = 0
    for tok in tokens:
        t = tok.lower()
        if t and t in blob:
            score += 3 if len(tok) >= 3 else 2
    return score


def _extract_dom_form_fields(
    page_data: str,
    *,
    limit: int = 16,
    question: str = "",
    page_map: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """从页面地图抽出表单「标签=值」（有值优先，问句命中提权）。

    Args:
        page_data: 含旧版地图 JSON 或「表单:」可读行。
        limit: 最多条数。
        question: 可选问句，用于把相关字段排前。
        page_map: 结构化 DOM（优先）。
    """
    rows: List[str] = []
    m = _resolved_page_map(page_data, page_map)

    if isinstance(m, dict):
        raw_fields = m.get("fields")
        if isinstance(raw_fields, list):
            for row in raw_fields[:40]:
                if isinstance(row, dict):
                    lab = str(row.get("label") or row.get("name") or "").strip()
                    val = str(row.get("value") or row.get("text") or "").strip()
                else:
                    continue
                if not lab:
                    continue
                line = f"{lab}={val}" if val else lab
                if line not in rows:
                    rows.append(line)

    if not rows:
        raw = page_data or ""
        idx = raw.find("表单:")
        if idx < 0:
            idx = raw.find("表单：")
        if idx >= 0:
            chunk = raw[idx + 3 : idx + 400]
            for part in re.split(r"[；;]\s*", chunk):
                line = part.strip()
                if len(line) < 2:
                    continue
                if line not in rows:
                    rows.append(line)

    toks = _question_tokens(question)
    if toks:
        rows.sort(key=lambda s: -_score_against_question(s, toks))
    return rows[: max(1, int(limit))]


# 审计短摘补充中文名（brief 表未覆盖的 pageData 键）
_EXTRA_PAGE_LABELS = {
    "focusopensteptitles": "未完成子步",
    "currentplanphase": "当前计划阶段",
    "planprimaryaction": "本屏首选去向",
    "plannextphase": "计划下一步阶段",
    "hasrequirementdraft": "本机有规格草稿",
    "requirementdraftchars": "规格草稿字数",
    "assessformisnotrequirementtext": "评估表单≠规格原文",
    "factorystatusline": "工厂状态一行",
    "running": "跑中数",
    "done": "完成数",
    "failed": "失败数",
    "paused": "暂停数",
    "selectedstagelabel": "当前卡住阶段",
    "selectedhopline": "当前 hop 实况",
    "selectedwhystuck": "当前卡住原因",
    "factorystophint": "工厂如何停止",
    "应用工厂下一步": "应用工厂下一步",
}

# 工厂状态题：审计 400 字摘须钉住短计数/hop，避免长 screen 挤掉后被判编造
_FACTORY_STATUS_PIN_KEYS = (
    "工厂状态一行",
    "factoryStatusLine",
    "跑中数",
    "完成数",
    "失败数",
    "暂停数",
    "待人审",
    "项目数",
    "已部署应用数",
    "卡住提示数",
    "当前项目",
    "当前项目阶段",
    "当前卡住阶段",
    "当前 hop 实况",
    "当前卡住原因",
    "应用工厂下一步",
    "工厂如何停止",
    "running",
    "done",
    "failed",
    "paused",
    "projectCount",
    "deployedAppCount",
    "selectedHopLine",
    "selectedStageLabel",
    "selectedWhyStuck",
    "factoryStopHint",
)

_FACTORY_STATUS_Q_CUES = (
    "状态",
    "进度",
    "卡住",
    "卡死",
    "暂停",
    "在做",
    "跑",
    "终止",
    "取消",
    "停止",
    "停掉",
    "系统",
    "工厂",
    "hop",
    "测试经理",
)


def _strip_page_map_json(text: str) -> str:
    """去掉「页面地图JSON:{...}」整段，避免审计摘塞原始地图。

    Args:
        text: pageData 原文。
    """
    raw = text or ""
    marker = "页面地图JSON:"
    idx = raw.find(marker)
    if idx < 0:
        marker = "页面地图JSON："
        idx = raw.find(marker)
    if idx < 0:
        return raw
    start = idx + len(marker)
    # 跳过空白后找 JSON 对象
    i = start
    while i < len(raw) and raw[i] in " \t":
        i += 1
    if i >= len(raw) or raw[i] != "{":
        return raw[:idx] + raw[start:]
    depth = 0
    j = i
    while j < len(raw):
        ch = raw[j]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                j += 1
                break
        j += 1
    return (raw[:idx] + raw[j:]).strip()


def format_page_data_excerpt(
    page_data: str,
    *,
    max_chars: int = 400,
    question: str = "",
    page_map: Optional[Dict[str, Any]] = None,
    focus_labels: Optional[List[str]] = None,
) -> str:
    """pageData 白话短摘：中文标签 + 是/否；不含页面地图 JSON。

    剥地图前先抽出 DOM 表单「标签=值」，避免答文引用表单而 page_data
    重查摘要丢字段（审计「重查未见却当事实」假阳性）。

    Args:
        page_data: 本轮 pageData 文本。
        max_chars: 截断上限。
        question: 可选问句，命中字段排前，避免长实况挤掉表单值。
        page_map: 结构化 DOM（优先抽表单）。
        focus_labels: 理解层勾选的字段标签，须钉在摘前（通用，非业务硬编码）。
    """
    from core.apps.digital_human.service.platform_status_brief import (
        _friendly_page_field_label,
        _parse_page_data_fields,
    )

    raw = page_data or ""
    # 为什么：reportPageData 常不含表单；表单在 DOM.fields / 旧版地图 JSON
    form_lines = _extract_dom_form_fields(
        raw, limit=12, question=question, page_map=page_map
    )
    cleaned = _strip_page_map_json(raw)
    fields = _parse_page_data_fields(cleaned)
    toks = _question_tokens(question)
    parts: List[str] = []
    seen_labs = set()
    for line in form_lines:
        s = (line or "").strip()
        if not s or s in parts:
            continue
        parts.append(s)
        lab = s.split("=", 1)[0].strip()
        if lab:
            seen_labs.add(lab)
            # 「现有技术栈 (选填)」与友好名「现有技术栈」对齐去重
            seen_labs.add(re.sub(r"[\s(（].*$", "", lab))
    factory_q = any(c in (question or "") for c in _FACTORY_STATUS_Q_CUES)
    focus_set = {
        str(x).strip()
        for x in (focus_labels or [])
        if str(x).strip()
    }
    focus_pinned: List[str] = []
    factory_pinned: List[str] = []
    for k, v in fields.items():
        if "页面地图" in k or k.startswith("{"):
            continue
        val = (v or "").strip()
        low = val.lower()
        if low == "true":
            val = "是"
        elif low == "false":
            val = "否"
        if not val:
            continue
        lab = _friendly_page_field_label(k)
        if lab == k:
            lab = _EXTRA_PAGE_LABELS.get(k.lower(), k)
        if lab in seen_labs or re.sub(r"[\s(（].*$", "", lab) in seen_labs:
            continue
        line = f"{lab}: {val}"
        # 理解层 focus 优先于工厂启发式钉前
        if focus_set and (
            lab in focus_set
            or k in focus_set
            or k.lower() in {x.lower() for x in focus_set if x.isascii()}
        ):
            if line not in focus_pinned:
                focus_pinned.append(line)
            continue
        # 工厂状态键优先钉前，避免 400 字截断后审计判「摘要无数字」
        if factory_q and (
            lab in _FACTORY_STATUS_PIN_KEYS
            or k in _FACTORY_STATUS_PIN_KEYS
            or k.lower() in {x.lower() for x in _FACTORY_STATUS_PIN_KEYS if x.isascii()}
        ):
            if line not in factory_pinned:
                factory_pinned.append(line)
            continue
        parts.append(line)
    if toks:
        parts.sort(key=lambda s: -_score_against_question(s, toks))
        pinned: List[str] = []
        for tok in toks:
            idx = cleaned.lower().find(tok.lower()) if tok.isascii() else cleaned.find(tok)
            if idx < 0:
                continue
            snip = re.sub(r"\s+", " ", cleaned[max(0, idx - 16) : idx + 48]).strip()
            if (
                snip
                and snip not in pinned
                and snip not in parts
                and snip not in factory_pinned
                and snip not in focus_pinned
            ):
                pinned.append(snip)
            if len(pinned) >= 3:
                break
        parts = pinned + parts
    if factory_pinned:
        parts = factory_pinned + parts
    if focus_pinned:
        parts = focus_pinned + parts
    blob = "；".join(parts)
    if not blob:
        # 无 k:v 时保留去地图后的短原文，避免卫生门把整页判空
        blob = re.sub(r"\s+", " ", cleaned).strip()
    if len(blob) <= max_chars:
        return blob
    return blob[:max_chars].rstrip() + "…"


def format_dom_excerpt(
    page_data: str,
    *,
    max_chars: int = 400,
    question: str = "",
    page_map: Optional[Dict[str, Any]] = None,
) -> str:
    """DOM 短摘（标题 + 表单键值 + 控件 label），供 refetch / 提示用。

    Args:
        page_data: 本轮 pageData。
        max_chars: 截断上限。
        question: 可选问句，表单命中排前。
        page_map: 结构化 DOM（优先；来自 context.dom）。
    """
    m = _resolved_page_map(page_data, page_map)

    parts: List[str] = []
    if isinstance(m, dict):
        title = str(m.get("title") or m.get("heading") or "").strip()
        if title:
            parts.append(f"标题:{title}")
        heads = m.get("headings") or []
        if not title and isinstance(heads, list) and heads:
            h0 = str(heads[0] or "").strip()
            if h0:
                parts.append(f"标题:{h0}")
    form_lines = _extract_dom_form_fields(
        page_data, limit=12, question=question, page_map=page_map
    )
    if form_lines:
        parts.append("表单:" + "；".join(form_lines))
    labels = extract_dom_labels(page_data, limit=16, page_map=page_map)
    if labels:
        parts.append("控件:" + "、".join(labels))
    if not parts:
        # 可读行回退
        raw = page_data or ""
        for label in ("顶栏按钮:", "按钮:", "页签:"):
            idx = raw.find(label)
            if idx >= 0:
                chunk = raw[idx : idx + 180].strip()
                if chunk:
                    parts.append(chunk)
    blob = "；".join(parts)
    if len(blob) <= max_chars:
        return blob
    return blob[:max_chars].rstrip() + "…"
