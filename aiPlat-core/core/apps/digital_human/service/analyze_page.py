"""析页：根据问时页面地图生成结构化分析（只读，不代点击）。

入口：``analyze_page_map``；供 voice_pipeline 在 LLM 前注入事实链。
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

# 问句意图 → 按钮文案加权关键词（仅用于排序，不得发明新按钮）
_INTENT_BUTTON_HINTS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("保存", ("保存", "save", "写入", "确认写入", "保存情节")),
    ("建议", ("建议", "说明书", "生成草稿", "sparkles")),
    ("节点", ("下一跳", "保存")),
    ("加节点", ("下一跳", "保存")),
    ("一步", ("下一跳",)),
    ("下一跳", ("下一跳",)),
    ("情节", ("保存情节", "保存")),
    ("状态", ("保存情节", "保存")),
    ("转移", ("保存情节", "保存")),
    ("结构", ("+ 类", "添加类", "保存")),
    ("关系", ("保存", "添加关系", "保存修改")),
    ("添加", ("添加", "新增", "新建", "一条", "+ 类")),
    ("操作", ("下一跳", "保存情节", "保存", "建议", "下一步", "选用", "沙盒推演", "决策血缘", "蜂群推演")),
    ("怎么", ("下一跳", "保存情节", "保存", "建议", "下一步", "选用", "沙盒推演", "决策血缘", "蜂群推演")),
    ("如何", ("沙盒推演", "决策血缘", "蜂群推演", "下一步", "保存")),
    ("沙盒", ("沙盒推演", "开始推演", "方案")),
    ("推演", ("沙盒推演", "蜂群推演", "开始推演", "方案")),
    ("场景", ("方案", "开始推演", "选择测试场景")),
    ("选场景", ("方案", "开始推演")),
    ("血缘", ("决策血缘",)),
    ("蜂群", ("蜂群推演",)),
    ("路径", ("下一跳", "建议", "保存")),
    ("拖", ("下一跳", "保存情节", "保存")),
)


def _salvage_truncated_page_map(blob: str) -> Optional[Dict[str, Any]]:
    """半截 / 截断 JSON 时捞 route、标题、按钮 label，禁止假「未见地图」。

    Args:
        blob: ``页面地图JSON:`` 后的原文（可不完整）。
    """
    raw = (blob or "").strip()
    if raw.endswith("…") or raw.endswith("..."):
        raw = raw.rstrip("…. \t\n")
    if not raw or ('"' not in raw and "{" not in raw):
        return None

    buttons: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for m in re.finditer(r'"label"\s*:\s*"((?:\\.|[^"\\])*)"', raw):
        lab = m.group(1).replace('\\"', '"').replace("\\n", " ").strip()
        if not lab or lab in seen or len(lab) > 64:
            continue
        seen.add(lab)
        buttons.append({"label": lab})

    headings: List[str] = []
    hm = re.search(r'"headings"\s*:\s*\[(.*?)(?:\]|$)', raw, re.DOTALL)
    if hm:
        for sm in re.finditer(r'"((?:\\.|[^"\\])*)"', hm.group(1)):
            h = sm.group(1).replace('\\"', '"').strip()
            if h and h not in headings:
                headings.append(h)

    route = ""
    rm = re.search(r'"route"\s*:\s*"((?:\\.|[^"\\])*)"', raw)
    if rm:
        route = rm.group(1).replace('\\"', '"').strip()

    if not buttons and not headings and not route:
        return None
    return {
        "route": route,
        "headings": headings[:8],
        "buttons": buttons[:40],
        "fields": [],
        "tabs": [],
        "dialogs": [],
        "sparse": True,
        "notes": ["salvaged_from_truncated_page_map"],
    }


def _extract_balanced_json_object(raw: str, start: int) -> Tuple[str, bool]:
    """从 raw[start] 的 ``{`` 起做括号配对（字符串内括号忽略）。

    Args:
        raw: 全文。
        start: ``{`` 下标。

    Returns:
        (片段, 是否完整闭合)。
    """
    if start < 0 or start >= len(raw) or raw[start] != "{":
        return "", False
    depth = 0
    in_str = False
    esc = False
    j = start
    while j < len(raw):
        ch = raw[j]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return raw[start : j + 1], True
        j += 1
    return raw[start:j], False


def _parse_page_map_blob(page_data: str) -> Optional[Dict[str, Any]]:
    """从 pageData 文本中取出页面地图 JSON。

    用括号配对截取对象（允许后面还有路由/名词解释）；半截 JSON 则 salvage。

    Args:
        page_data: 前端 consultantPagePayload 文本。
    """
    raw = page_data or ""
    marker = "页面地图JSON:"
    idx = raw.find(marker)
    if idx < 0:
        marker = "页面地图JSON："
        idx = raw.find(marker)
    if idx < 0:
        return None
    i = idx + len(marker)
    while i < len(raw) and raw[i] in " \t":
        i += 1
    if i >= len(raw) or raw[i] != "{":
        return _salvage_truncated_page_map(raw[idx + len(marker) :])

    blob, complete = _extract_balanced_json_object(raw, i)
    if complete:
        try:
            data = json.loads(blob)
            return data if isinstance(data, dict) else None
        except Exception:
            return _salvage_truncated_page_map(blob)
    # 未闭合：预算截断或 voice 指针截断
    return _salvage_truncated_page_map(blob or raw[i:])


def _page_map_from_visible_text(page_data: str) -> Optional[Dict[str, Any]]:
    """无 JSON 地图时，从「顶栏按钮:/按钮:」可读摘回退成地图。

    Args:
        page_data: consultantPagePayload 文本。
    """
    raw = page_data or ""
    buttons: List[Dict[str, Any]] = []
    seen = set()

    def _push_labels(chunk: str, zone: str) -> None:
        for part in re.split(r"[、,，|/]", chunk):
            lab = part.strip()
            if not lab or lab in seen or len(lab) > 48:
                continue
            seen.add(lab)
            buttons.append({"label": lab, "zone": zone})

    for m in re.finditer(r"顶栏按钮\s*[:：]\s*([^\n；]+)", raw):
        _push_labels(m.group(1), "toolbar")
    for m in re.finditer(r"弹窗按钮\s*[:：]\s*([^\n；]+)", raw):
        _push_labels(m.group(1), "dialog")
    # 「按钮:」勿误吃「顶栏按钮:」——用负向看后：前面不是「栏」
    for m in re.finditer(r"(?<![栏窗])按钮\s*[:：]\s*([^\n；]+)", raw):
        _push_labels(m.group(1), "main")

    headings: List[str] = []
    hm = re.search(r"标题\s*[:：]\s*([^\n；]+)", raw)
    if hm:
        headings = [x.strip() for x in re.split(r"\s*/\s*", hm.group(1)) if x.strip()]

    if not buttons and not headings:
        return None
    return {
        "headings": headings[:8],
        "buttons": buttons[:40],
        "fields": [],
        "tabs": [],
        "dialogs": [],
        "notes": ["由可见摘回退生成地图（非完整 JSON）"],
        "sparse": len(buttons) < 2,
    }


def _labels_from_map(page_map: Dict[str, Any]) -> List[str]:
    """收集地图中出现过的可见文案。"""
    out: List[str] = []
    for h in page_map.get("headings") or []:
        if str(h).strip():
            out.append(str(h).strip())
    for b in page_map.get("buttons") or []:
        if isinstance(b, dict) and str(b.get("label") or "").strip():
            out.append(str(b.get("label")).strip())
        elif str(b).strip():
            out.append(str(b).strip())
    for f in page_map.get("fields") or []:
        if isinstance(f, dict):
            lab = str(f.get("label") or "").strip()
            if lab:
                out.append(lab)
    for t in page_map.get("tabs") or []:
        if isinstance(t, dict) and str(t.get("label") or "").strip():
            out.append(str(t.get("label")).strip())
    for s in page_map.get("statusChips") or []:
        if str(s).strip():
            out.append(str(s).strip())
    for d in page_map.get("dialogs") or []:
        if isinstance(d, dict) and str(d.get("title") or "").strip():
            out.append(str(d.get("title")).strip())
    seen = set()
    uniq: List[str] = []
    for x in out:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    return uniq


def _is_toolbar_button(button: Dict[str, Any]) -> bool:
    """是否顶栏/全局 chrome 按钮（进度/下一步问句默认不当主建议）。"""
    return str(button.get("zone") or "").strip().lower() == "toolbar"


def _is_screen_action_question(question: str) -> bool:
    """进度 / 下一步 / 本页操作类问句：建议动作优先主区 CTA。"""
    q = question or ""
    return any(
        k in q
        for k in (
            "下一步",
            "接下来",
            "怎么",
            "如何",
            "操作",
            "点哪",
            "进度",
            "做到",
            "程度",
            "开始",
            "构建",
            "保存",
        )
    )


def _score_button(label: str, question: str) -> int:
    """按问句给按钮打分（越高越相关）。"""
    lab = label or ""
    q = question or ""
    score = 0
    # 问句中文块出现在按钮里
    for tok in re.findall(r"[\u4e00-\u9fff]{2,}|[A-Za-z]{3,}", q):
        if tok in lab:
            score += 5
    for intent, hints in _INTENT_BUTTON_HINTS:
        if intent in q:
            for h in hints:
                if h.lower() in lab.lower():
                    score += 3
    if "保存" in lab:
        score += 1
    # 工厂新建等主 CTA
    if any(k in q for k in ("构建", "新建", "做到", "程度", "进度", "下一步")):
        if "开始构建" in lab or lab in ("开始", "新建", "创建"):
            score += 8
    # 「加节点」场景：下一跳优先；「添加一条诊断路径」易误导，降权
    if any(k in q for k in ("节点", "下一跳", "加一步", "接上")):
        if "下一跳" in lab:
            score += 8
        if "添加一条" in lab or "添加一条诊断路径" in lab:
            score -= 6
    # 情节：保存情节优先
    if any(k in q for k in ("情节", "状态机", "状态", "转移", "生命周期")):
        if "保存情节" in lab:
            score += 8
        if "保存（供 FDE" in lab or "下一跳" in lab:
            score -= 4
    # 结构：加类 / 关系弹窗保存优先于诊断路径按钮
    if any(k in q for k in ("结构", "类关系", "加关系", "新建关系", "加类")) and "路径" not in q:
        if "+ 类" in lab or "添加类" in lab or "添加关系" in lab or "保存修改" in lab:
            score += 6
        if "下一跳" in lab or "添加一条诊断" in lab:
            score -= 4
    return score


def _rank_button_score(button: Dict[str, Any], question: str) -> int:
    """排序分：顶栏默认降权，避免「通知中心」等抢下一步建议。"""
    lab = str(button.get("label") or "")
    score = _score_button(lab, question)
    if _is_toolbar_button(button):
        # 为什么：问句已点名该顶栏能力（如「沙盒推演怎么点」）时不降权。
        if lab and lab in (question or ""):
            return score
        score -= 10
    return score


def resolve_dom_map(
    page_map: Optional[Dict[str, Any]] = None,
    page_data: str = "",
) -> Tuple[Optional[Dict[str, Any]], str]:
    """解析本轮 DOM：结构化对象优先，文本仅兼容旧客户端。

    Args:
        page_map: context.dom / variables.page_map。
        page_data: pageData 文本（可含旧版「页面地图JSON」）。

    Returns:
        (地图 dict 或 None, status: present|trimmed|absent|legacy_text|truncated_marker)。
    """
    if isinstance(page_map, dict) and page_map:
        status = "trimmed" if page_map.get("trimmed") else "present"
        return page_map, status
    parsed = _parse_page_map_blob(page_data)
    if parsed:
        notes = parsed.get("notes") or []
        if parsed.get("trimmed") or any("salvaged" in str(n) for n in notes):
            return parsed, "trimmed"
        return parsed, "legacy_text"
    visible = _page_map_from_visible_text(page_data)
    if visible:
        return visible, "legacy_text"
    raw = page_data or ""
    if "页面地图JSON:" in raw or "页面地图JSON：" in raw:
        return None, "truncated_marker"
    return None, "absent"


def analyze_page_map(
    page_data: str = "",
    *,
    question: str = "",
    page_map: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """分析当前页地图，产出顾问可用的结构化结论。

    Args:
        page_data: pageData 文本实况；可空。旧客户端可含「页面地图JSON」。
        question: 用户问句（用于挑选相关按钮）。
        page_map: 结构化 DOM（优先；来自 context.dom）。

    Returns:
        ok / summary / buttons / suggestions / anti_patterns / source。
    """
    pm, map_status = resolve_dom_map(page_map, page_data)
    source = "page_map" if map_status in ("present", "trimmed") else map_status
    if map_status == "legacy_text":
        source = "page_map" if _parse_page_map_blob(page_data) else "visible_text"
    if not pm:
        if map_status == "truncated_marker":
            return {
                "ok": True,
                "sparse": True,
                "summary": (
                    "页面地图已注入，但未能解析出控件（可能被预算截断）。"
                    "结合顶栏/按钮摘指路，勿编造未出现的按钮。"
                ),
                "buttons": [],
                "fields": [],
                "tabs": [],
                "suggestions": [],
                "anti_patterns": [
                    "地图标记已在，禁止声称本轮没有地图；控件名仍须来自可解析碎片或可见摘。"
                ],
                "honesty": "仅知：地图已注入但 JSON 不完整。",
                "source": "truncated_marker",
                "map_status": map_status,
            }
        return {
            "ok": False,
            "sparse": True,
            "summary": "本轮未见页面地图（可能未渲染或审核实况优先占用预算）。",
            "buttons": [],
            "fields": [],
            "tabs": [],
            "suggestions": [],
            "anti_patterns": [
                "不要编造未见的按钮名；可请用户切换页签或再说一次。"
            ],
            "honesty": "仅知：无页面地图。",
            "source": "none",
            "map_status": "absent",
        }

    labels = _labels_from_map(pm)
    buttons: List[Dict[str, Any]] = []
    for b in pm.get("buttons") or []:
        if isinstance(b, dict):
            item: Dict[str, Any] = {
                "label": str(b.get("label") or "").strip(),
                "disabled": bool(b.get("disabled")),
            }
            zone = str(b.get("zone") or "").strip()
            if zone:
                item["zone"] = zone
            buttons.append(item)
    fields: List[Dict[str, Any]] = []
    for f in pm.get("fields") or []:
        if isinstance(f, dict):
            fields.append(
                {
                    "label": str(f.get("label") or "").strip(),
                    "value": str(f.get("value") or "").strip(),
                }
            )
    tabs: List[Dict[str, Any]] = []
    for t in pm.get("tabs") or []:
        if isinstance(t, dict) and str(t.get("label") or "").strip():
            tabs.append(
                {
                    "label": str(t.get("label")).strip(),
                    "selected": bool(t.get("selected")),
                }
            )

    headings = [str(h) for h in (pm.get("headings") or []) if str(h).strip()]
    status = [str(s) for s in (pm.get("statusChips") or []) if str(s).strip()]
    dialogs = []
    for d in pm.get("dialogs") or []:
        if isinstance(d, dict) and d.get("title"):
            dialogs.append(str(d.get("title")))
    notes = [str(n) for n in (pm.get("notes") or []) if str(n).strip()]
    sparse = bool(pm.get("sparse")) or (
        len(buttons) + len(fields) + len(tabs) < 2 and len(headings) < 2
    )

    q = (question or "").strip()
    enabled = [b for b in buttons if b.get("label") and not b.get("disabled")]
    main_enabled = [b for b in enabled if not _is_toolbar_button(b)]
    # 为什么：地图常把 toolbar 排在前面；画面操作题若仍按列表首条建议，会误推「通知中心」。
    # 例外：问句已点名某顶栏按钮（如「沙盒推演怎么点」）须保留进建议池。
    named_toolbar = [
        b
        for b in enabled
        if _is_toolbar_button(b) and str(b.get("label") or "") in q
    ]
    if main_enabled and _is_screen_action_question(q):
        suggest_pool = list(main_enabled) + named_toolbar
    else:
        suggest_pool = enabled
    ranked = sorted(
        suggest_pool,
        key=lambda b: _rank_button_score(b, q),
        reverse=True,
    )
    suggestions: List[str] = []
    # 问场景：优先点名地图里已有的「方案*」按钮，禁止臆造「场景下拉」
    if any(k in q for k in ("场景", "怎么选", "哪里选", "选哪", "如何选", "在哪选")):
        plan_btns = [
            str(b.get("label"))
            for b in buttons
            if b.get("label") and "方案" in str(b.get("label")) and not b.get("disabled")
        ]
        for lab in plan_btns[:4]:
            suggestions.append(f"可点「{lab}」勾选场景")
    for b in ranked[:5]:
        lab = str(b.get("label"))
        score = _rank_button_score(b, q)
        named = bool(lab and lab in q)
        # 有主区按钮时：禁止用零分顶栏「填满」建议；问句点名的顶栏除外。
        if score > 0 or named:
            suggestions.append(f"可点「{lab}」")
        elif not suggestions and not _is_toolbar_button(b):
            suggestions.append(f"可点「{lab}」")
        if len(suggestions) >= 5:
            break
    if not suggestions and suggest_pool:
        for b in suggest_pool[:4]:
            if b.get("label"):
                suggestions.append(f"可见按钮「{b['label']}」")
    elif not suggestions and enabled:
        # 仅顶栏可见时才回退顶栏，并标明来源
        for b in enabled[:3]:
            if b.get("label"):
                suggestions.append(f"可见顶栏「{b['label']}」")

    summary_bits = []
    if headings:
        summary_bits.append("标题：" + " / ".join(headings[:4]))
    if tabs:
        tab_txt = "、".join(
            (f"【{t['label']}】" if t.get("selected") else t["label"]) for t in tabs[:8]
        )
        summary_bits.append("页签：" + tab_txt)
    if dialogs:
        summary_bits.append("弹窗：" + "、".join(dialogs[:2]))
    if status:
        summary_bits.append("状态：" + " | ".join(status[:4]))
    if fields:
        summary_bits.append(
            "表单："
            + "；".join(
                f"{f['label']}" + (f"={f['value']}" if f.get("value") else "")
                for f in fields[:6]
                if f.get("label")
            )
        )
    if buttons:
        summary_bits.append(
            "按钮："
            + "、".join(
                (f"{b['label']}(禁用)" if b.get("disabled") else b["label"])
                for b in buttons[:8]
                if b.get("label")
            )
        )
    if sparse:
        summary_bits.append("稀疏地图：仅见当前可见部分（虚拟列表/未挂载可能未收录）")

    anti = [
        "回答里的按钮/字段/页签名必须来自本页地图，禁止臆造。",
        "只根据地图里的按钮/下拉/表单指路；禁止依据旁白文案；有「方案A/B…」即场景入口，「推演模式」下拉不是场景列表。",
        "推理路径页：加节点看画布上方紫框「下一跳」；若见「需求缺口/查不到下游」须按需求解释（缺下游关联）并指路补结构，勿假装有芯片；禁止在路径里手填关系。",
        "情节页：拖状态/连转移后点「保存情节」；禁止把「生成」当保存，也勿指去推理路径。",
        "结构页：把手拖线新建关系或「+ 类」；日常灌实例用「从文档生成」，不是本模式。",
    ]
    if sparse:
        anti.append("须声明「仅根据当前可见控件」；不要假装看到完整列表。")
    if map_status == "trimmed" or pm.get("trimmed"):
        anti.append("地图已按预算裁短，仍禁止说「未见页面地图」。")
    honesty = (
        "仅根据问时 DOM 页面地图（或可见按钮摘）；"
        "地图里有的按钮禁止说「本页未见」；未出现在地图中的控件视为不可见。"
        "词义走知识查询，不依赖名词表。"
    )
    if notes:
        honesty += " " + " ".join(notes[:2])

    return {
        "ok": True,
        "sparse": sparse,
        "summary": "；".join(summary_bits) if summary_bits else "页面地图已取得，但可见控件很少。",
        "route": str(pm.get("route") or ""),
        "headings": headings,
        "buttons": buttons,
        "fields": fields,
        "tabs": tabs,
        "statusChips": status,
        "dialogs": dialogs,
        "labels": labels[:40],
        "suggestions": suggestions,
        "anti_patterns": anti,
        "honesty": honesty,
        "notes": notes,
        "source": source,
        "map_status": map_status if map_status != "legacy_text" else (
            "trimmed" if pm.get("trimmed") else "present"
        ),
    }


def format_page_analysis_for_prompt(analysis: Dict[str, Any]) -> str:
    """把析页结果压成注入 LLM 的短文本。

    Args:
        analysis: ``analyze_page_map`` 返回值。
    """
    if not isinstance(analysis, dict):
        return ""
    lines = ["【析页结果】"]
    # 为什么：诚实锁文案必须先于摘要，防止模型忽略 sparse/未见控件声明而编造按钮。
    if analysis.get("honesty"):
        lines.append(str(analysis["honesty"]))
    if analysis.get("summary"):
        lines.append(str(analysis["summary"]))
    if analysis.get("suggestions"):
        lines.append("建议动作：" + "；".join(str(x) for x in analysis["suggestions"][:5]))
    if analysis.get("anti_patterns"):
        lines.append("反模式：" + "；".join(str(x) for x in analysis["anti_patterns"][:4]))
    # 为什么：ok=False 时仍保留 summary，避免调用方只看 ok 而丢掉「未见」说明。
    if analysis.get("ok") is False and analysis.get("summary"):
        lines.append(str(analysis.get("summary")))
    return "\n".join(lines)
