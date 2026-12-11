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


def _parse_page_map_blob(page_data: str) -> Optional[Dict[str, Any]]:
    """从 pageData 文本中取出页面地图 JSON。

    Args:
        page_data: 前端 consultantPagePayload 文本。
    """
    raw = page_data or ""
    marker = "页面地图JSON:"
    idx = raw.find(marker)
    if idx < 0:
        return None
    blob = raw[idx + len(marker) :].strip()
    if blob.endswith("…"):
        blob = blob[:-1]
    try:
        data = json.loads(blob)
        return data if isinstance(data, dict) else None
    except Exception:
        end = blob.rfind("}")
        if end > 0:
            try:
                data = json.loads(blob[: end + 1])
                return data if isinstance(data, dict) else None
            except Exception:
                return None
    return None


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


def analyze_page_map(
    page_data: str = "",
    *,
    question: str = "",
    page_map: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """分析当前页地图，产出顾问可用的结构化结论。

    Args:
        page_data: 含「页面地图JSON」的注入文本；可空。
        question: 用户问句（用于挑选相关按钮）。
        page_map: 若调用方已解析地图可直接传入。

    Returns:
        ok / summary / buttons / suggestions / anti_patterns / source。
    """
    pm = page_map if isinstance(page_map, dict) else _parse_page_map_blob(page_data)
    source = "page_map"
    if not pm:
        pm = _page_map_from_visible_text(page_data)
        source = "visible_text"
    if not pm:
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
    ranked = sorted(
        [b for b in buttons if b.get("label") and not b.get("disabled")],
        key=lambda b: _score_button(str(b.get("label")), q),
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
        if _score_button(lab, q) > 0 or not suggestions:
            suggestions.append(f"可点「{lab}」")
        if len(suggestions) >= 5:
            break
    if not suggestions and buttons:
        for b in buttons[:4]:
            if b.get("label") and not b.get("disabled"):
                suggestions.append(f"可见按钮「{b['label']}」")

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
    honesty = (
        "仅根据问时 DOM 页面地图（或可见按钮摘）；"
        "地图里有的按钮禁止说「本页未见」；未出现在地图中的控件视为不可见。"
        "答法包不是控件目录。"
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
