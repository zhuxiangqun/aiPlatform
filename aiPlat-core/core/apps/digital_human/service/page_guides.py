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

    fields = _parse_fields(page_data or "")
    raw = page_data or ""

    # 为什么：须先于「画面 howto 不定稿」闸；凭 pageData 实况定稿，不扫「报告/诊断」词表
    if _asks_diagnosis_pending(q, fields=fields, raw=raw):
        ans = _compose_diagnosis_pending(fields, raw)
        if ans:
            return ans

    # 为什么：三道缺口/拼组/采用凭 pageData 定稿；无摘要不编造认领人名
    if _asks_capability_gap_stance(q):
        ans = _compose_capability_gap_stance(fields)
        if ans:
            return ans

    if is_screen_howto_question(q) and not _has_any(q, _INTENT_CUES["next_step"]):
        if not _has_any(q, _WHERE_CUES) and not _has_any(q, _HARM_CUES):
            return None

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


_CAPABILITY_GAP_CUES: Tuple[str, ...] = (
    "缺哪一道",
    "哪一道缺口",
    "三道缺口",
    "主缺口",
    "翻译教练",
    "交付教练",
    "接线教练",
    "拼组",
    "判断席",
    "工程席",
    "谁该写验收",
    "写验收标准",
    "采用了吗",
    "采用信号",
    "有没有人用",
    "已上线",
    "别人在用",
    "别人开始依赖",
    "接力",
    "可编程",
    "可交 Agent",
    "可交Agent",
    "须人判断",
    "人机接力",
    "场景 Eval",
    "场景Eval",
    "什么叫变好",
    "什么算正确",
    "允许知道什么",
    "允许错到",
    "进场三问",
    "结果签收",
    "签收席",
    "三层运行时",
    "语义层",
    "控制层",
    "服务层",
    "旁路",
    "CRM",
    "ERP",
    "AI-Native",
    "AI Native",
    "生产闭环",
    "现场回灌",
    "回灌",
    "现场观察",
    "坐旁边",
    "绕开系统",
    "影子流程",
)


def _asks_capability_gap_stance(question: str) -> bool:
    """是否在问三道缺口 / 拼组 / 采用 / stance。

    Args:
        question: 用户问句。
    """
    q = (question or "").strip()
    if not q:
        return False
    return any(c in q for c in _CAPABILITY_GAP_CUES)


def _compose_capability_gap_stance(fields: Dict[str, str]) -> str:
    """按 pageData 定稿三道 stance 短答；无实况则空（不定稿瞎编）。

    Args:
        fields: 已解析 pageData。
    """
    gap = _field_any(
        fields,
        "fdeActiveCapabilityGap",
        "fdeactivecapabilitygap",
        "本步主能力缺口",
    )
    squad = _field_any(
        fields,
        "fdeSquadRolesSummary",
        "fdesquadrolessummary",
        "拼组认领摘要",
    )
    adopt = _field_any(
        fields,
        "fdeAdoptionBrief",
        "fdeadoptionbrief",
        "采用信号摘要",
    )
    adopt_golive = _field_any(
        fields,
        "fdeAdoptionGoLiveGate",
        "fdeadoptiongolivegate",
        "采用上线诚实门",
    )
    relay = _field_any(
        fields,
        "fdeRelayHealth",
        "fderelayhealth",
        "三道接力健康",
    )
    pass_when = _field_any(
        fields,
        "deliveryPlanPassWhen",
        "deliveryplanpasswhen",
        "当前步过关标准",
    )
    prog = _field_any(
        fields,
        "fdeStepProgrammability",
        "fdestepprogrammability",
        "本步可编程性",
    )
    eval_brief = _field_any(
        fields,
        "fdeScenarioEvalBrief",
        "fdescenarioevalbrief",
        "场景Eval摘要",
    )
    agent_warn = _field_any(
        fields,
        "fdeAgentEvalWarn",
        "fdeagentevalwarn",
        "可交Agent但无Eval警示",
    )
    entry_three = _field_any(
        fields,
        "fdeEntryThreeBrief",
        "fdeentrythreebrief",
        "进场三问摘要",
    )
    entry_three_warn = _field_any(
        fields,
        "fdeAgentEntryThreeWarn",
        "fdeagententrythreewarn",
        "可交Agent但三问未齐警示",
    )
    field_obs = _field_any(
        fields,
        "fdeFieldObsBrief",
        "fdefieldobsbrief",
        "现场观察摘要",
    )
    field_obs_warn = _field_any(
        fields,
        "fdeFieldObsWarn",
        "fdefieldobswarn",
        "翻译缺现场观察警示",
    )
    ontology = _field_any(
        fields,
        "fdeOntologyLayersBrief",
        "fdeontologylayersbrief",
        "AI-Native三层摘要",
    )
    legacy = _field_any(
        fields,
        "fdeLegacyBoundaryBrief",
        "fdelegacyboundarybrief",
        "CRM/ERP旁路边界",
    )
    honesty = _field_any(
        fields,
        "fdeAiNativeHonestyGate",
        "fdeainativehonestygate",
        "AI-Native生产诚实门",
    )
    backprop = _field_any(
        fields,
        "fdeBackpropBrief",
        "fdebackpropbrief",
        "现场回灌摘要",
    )
    if not any(
        (
            gap,
            squad,
            adopt,
            adopt_golive,
            relay,
            pass_when,
            prog,
            eval_brief,
            agent_warn,
            entry_three,
            entry_three_warn,
            field_obs,
            field_obs_warn,
            ontology,
            legacy,
            honesty,
            backprop,
        )
    ):
        return ""

    stance = "顾问"
    if "翻译" in gap:
        stance = "翻译教练"
    elif "交付" in gap:
        stance = "交付教练"
    elif "接线" in gap:
        stance = "接线教练"

    lines: List[str] = [f"【{stance}】指导≠代执行。"]
    if gap:
        lines.append(gap)
    if prog:
        lines.append(prog)
    if pass_when:
        lines.append(f"过关：{pass_when}")
    if eval_brief:
        lines.append(eval_brief)
    if entry_three:
        lines.append(entry_three)
    if entry_three_warn:
        lines.append(entry_three_warn)
    if field_obs:
        lines.append(field_obs)
    if field_obs_warn:
        lines.append(field_obs_warn)
    if agent_warn:
        lines.append(agent_warn)
    if squad:
        lines.append(squad)
        if "未齐" in squad or "缺判断" in squad:
            lines.append("判断席应先写验收标准（什么算好/能错到哪），再让工程席交付。")
        if "结果签收" in squad or "签收席" in squad:
            lines.append("结果签收席对客户线程业务结果负责，不是只提建议。")
    if ontology:
        lines.append(ontology)
    if legacy:
        lines.append(legacy)
    # 为什么：诚实门/采用上线句必须原样念出，禁止顾问在无 pageData 时改口宣称闭环或已上线
    if honesty:
        lines.append(honesty)
    if backprop:
        lines.append(backprop)
    if adopt:
        lines.append(adopt)
    if adopt_golive:
        lines.append(adopt_golive)
    if relay:
        lines.append(relay)
    # 为什么：无书面三问实况时才贴模板，避免与本页摘要重复或盖过「未齐」警示
    if not entry_three:
        lines.append(
            "进场三问（有书面答案再交 Agent）：允许知道什么？什么结果算正确？允许错到哪？"
        )
    lines.append("旁路不替代 CRM/ERP；无签收/Eval/三层证据禁宣称 AI-Native 生产闭环。")
    lines.append("我只指路与念实况，不代跑部署/审批/改诊断正文。")
    return "\n".join(lines).strip()


def _diagnosis_pending_summary(fields: Dict[str, str]) -> str:
    """读本页已上报的待确认摘要（无则空）。

    Args:
        fields: 已解析 pageData。
    """
    return _field_any(
        fields,
        "diagnosisPendingConfirmSummary",
        "diagnosispendingconfirmsummary",
        "诊断报告待确认摘要",
    )


def _diagnosis_pending_count(fields: Dict[str, str]) -> str:
    """读本页待确认条数（可空）。

    Args:
        fields: 已解析 pageData。
    """
    return _field_any(
        fields,
        "diagnosisPendingConfirmCount",
        "diagnosispendingconfirmcount",
        "诊断报告待确认条数",
    )


def _split_pending_summary_items(summary: str) -> List[str]:
    """把摘要拆成条目文本（去编号）。

    Args:
        summary: pageData 摘要，如 ``1) a | 2) b``。
    """
    raw = (summary or "").strip()
    if not raw:
        return []
    parts = re.split(r"\s*\|\s*|；|;", raw)
    out: List[str] = []
    for p in parts:
        s = re.sub(r"^\d+[)）.、.]\s*", "", (p or "").strip())
        if s:
            out.append(s)
    return out


def _question_overlaps_pending_items(question: str, items: List[str]) -> bool:
    """问句与摘要条目是否双向子串重叠。

    Args:
        question: 用户问句。
        items: 摘要条目。
    """
    q = (question or "").strip()
    if not q or not items:
        return False
    for it in items:
        t = (it or "").strip()
        if len(t) < 4:
            continue
        if t in q or q in t:
            return True
        # 取条目前缀防摘要截断后仍能命中
        head = t[:12]
        if len(head) >= 4 and head in q:
            return True
    return False


def _is_pending_howto_question(question: str) -> bool:
    """是否在问「怎么处理」类短意图（有摘要实况时才与定稿联用）。

    Args:
        question: 用户问句。
    """
    q = (question or "").strip()
    if not q:
        return False
    # 为什么：不扫「报告/诊断」；仅识别处理意图，且排除「下一步/去向」以免抢答
    if _has_any(q, _INTENT_CUES["next_step"]) or _has_any(q, _WHERE_CUES):
        return False
    return any(
        x in q
        for x in ("怎么做", "怎么办", "怎么处理", "如何处理", "如何做", "该怎么")
    )


def _asks_diagnosis_pending(
    question: str,
    *,
    fields: Optional[Dict[str, str]] = None,
    raw: str = "",
) -> bool:
    """本页有待确认摘要，且问句与条目重叠或在问怎么处理 → 定稿。

    为什么：不问句扫业务词表；无摘要（含仅有 hasDiagnosisReport）不定稿，交给取证。

    Args:
        question: 用户问句。
        fields: 已解析 pageData（可空）。
        raw: 含页面地图的原文（保留扩展）。
    """
    _ = raw
    q = (question or "").strip()
    if not q:
        return False
    summary = _diagnosis_pending_summary(fields or {})
    if not summary:
        return False
    items = _split_pending_summary_items(summary)
    if _question_overlaps_pending_items(q, items):
        return True
    return _is_pending_howto_question(q)


def _compose_diagnosis_pending(fields: Dict[str, str], raw: str) -> str:
    """定稿：念摘要条目；动作只引用本轮 DOM 真实出现的按钮 label。

    Args:
        fields: 已解析 pageData。
        raw: 含页面地图的原文。
    """
    summary = _diagnosis_pending_summary(fields)
    if not summary:
        return ""
    count = _diagnosis_pending_count(fields)
    n = count or str(len(_split_pending_summary_items(summary)) or "若干")
    lines: List[str] = [
        f"本页待确认约 {n} 条（pageData 实况）：",
        summary,
    ]
    labels = _map_button_labels(raw)
    actions: List[str] = []
    for lb in labels:
        if "智能澄清" in lb:
            actions.append(f"点「{lb}」按报告逐项答")
            break
    for lb in labels:
        if "更新诊断" in lb:
            actions.append(f"点「{lb}」提交答复并重生成")
            break
    if actions:
        lines.append("你可以：" + "；".join(actions) + "。")
    return "\n".join(lines).strip()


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
