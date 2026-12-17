"""页面字段/DOM 辅助（遗留）。

生产路径（voice_pipeline）已拆除答法包定稿短路；本模块仅保留：
- 意图判定 helper（如 is_screen_howto_question）供选源/澄清
- 单测与兼容调用 try_answer_from_page_guides（读 pageData/DOM，不读名词表）

词义/机制一律走知识层，不注入 guideGlossary。
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple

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

# 为什么：「怎么使用」不含子串「怎么用」，须单独认，否则澄清门会把「这个画面」当指代不明
_SCREEN_HOWTO_USE_CUES: Tuple[str, ...] = (
    "怎么用",
    "如何用",
    "怎样用",
    "怎么使用",
    "如何使用",
    "怎样使用",
    "应该怎么用",
    "应该怎么使用",
)
_SCREEN_HOWTO_PAGE_CUES: Tuple[str, ...] = (
    "画面",
    "这页",
    "本页",
    "这个页",
    "当前页",
    "这个页面",
)

# 为什么：「是干什么的」不含「怎么用」，否则会掉 LLM→诚实降级只列按钮
_SCREEN_PURPOSE_CUES: Tuple[str, ...] = (
    "是干什么的",
    "干什么用的",
    "是做什么的",
    "做什么用的",
    "用来干什么",
    "用来做什么",
    "有什么用",
    "是干嘛的",
    "干嘛用的",
    "做什么的",
)

# 为什么：与「去哪里」去向问分开；只认「我在哪一屏」
_WHERE_AM_I_CUES: Tuple[str, ...] = (
    "哪个画面",
    "哪一个画面",
    "在哪个画面",
    "在哪个页",
    "在哪一页",
    "哪个页面",
    "哪一个页面",
    "我在哪",
    "我现在在哪",
    "当前是什么页",
    "这是哪一页",
    "现在在哪页",
    "当前页面是",
    "这是什么页",
    "这是什么画面",
    "当前画面是",
)


def is_screen_howto_question(question: str) -> bool:
    """是否在问「看懂/操作/本页用途」（有 purpose/DOM/what 则可定稿）。

    Args:
        question: 用户问句。
    """
    q = (question or "").strip()
    if not q:
        return False
    if any(c in q for c in _SCREEN_HOWTO_CUES):
        return True
    if any(u in q for u in _SCREEN_HOWTO_USE_CUES) and any(
        x in q for x in _SCREEN_HOWTO_PAGE_CUES
    ):
        return True
    # 「这个画面是干什么的」→ 用途定向，与怎么用同走 compose
    if any(p in q for p in _SCREEN_PURPOSE_CUES) and any(
        x in q for x in _SCREEN_HOWTO_PAGE_CUES
    ):
        return True
    if ("怎么填" in q or "怎么配" in q) and any(
        x in q for x in ("画面", "这页", "本页", "这个页")
    ):
        return True
    return False


def is_where_am_i_question(question: str) -> bool:
    """是否在问「我现在在哪个画面/页」（全站定向，非去向）。

    Args:
        question: 用户问句。
    """
    q = (question or "").strip()
    if not q:
        return False
    # 为什么：去向问含「哪里」但应走本屏首选去向，不抢画面定向
    if _has_any(q, _WHERE_CUES):
        return False
    return any(c in q for c in _WHERE_AM_I_CUES)


def _has_any(text: str, keys: Any) -> bool:
    if not keys:
        return True
    return any(str(k) and str(k) in text for k in keys)


def _merge_page_context_fields(
    fields: Dict[str, str],
    page_context: Any = None,
) -> Dict[str, str]:
    """把浮层 route/label/purpose 并入 fields（不覆盖已有 pageData 键）。

    Args:
        fields: 已解析 pageData。
        page_context: dict 或 route 字符串。
    """
    out = dict(fields or {})
    if isinstance(page_context, Mapping):
        route = str(page_context.get("route") or "").strip()
        label = str(page_context.get("label") or "").strip()
        purpose = str(page_context.get("purpose") or "").strip()
    elif page_context:
        route = str(page_context).strip()
        label = ""
        purpose = ""
    else:
        return out
    if route and not _field_any(out, "路由", "route"):
        out["路由"] = route
    if label and not _field_any(out, "页名", "label", "当前页签名", "tabTitle"):
        out["页名"] = label
    if purpose and not _field_any(out, "本页目的", "purpose", "本页做什么", "what"):
        out["本页目的"] = purpose
    return out


def try_answer_from_page_guides(
    question: str,
    page_data: str = "",
    dialogue: str = "",
    page_context: Any = None,
) -> Optional[str]:
    """平台统一答法规则；命中则定稿，否则 None。

    Args:
        question: 用户问句。
        page_data: 本轮顾问 payload（含页面地图JSON + pageData 文本）。
        dialogue: 本会话近轮（追问指代「这个功能」时用）。
        page_context: 浮层 route/label/purpose（画面定向用）。
    """
    q = (question or "").strip()
    if not q:
        return None
    dlg = (dialogue or "").strip()

    fields = _merge_page_context_fields(_parse_fields(page_data or ""), page_context)
    raw = page_data or ""

    # 为什么：须先于「画面 howto 不定稿」闸；凭 pageData 实况定稿，不扫「报告/诊断」词表
    if _asks_diagnosis_pending(q, fields=fields, raw=raw):
        ans = _compose_diagnosis_pending(fields, raw)
        if ans:
            return ans

    # 为什么：词义/整合边界走知识层+Agent；禁止名词表或硬编码答法定稿
    if (
        _asks_field_obs_write(q)
        or _asks_clarify_button(q, dialogue=dlg)
        or _asks_clarify_vs_submit(q, dialogue=dlg)
    ):
        return None

    # 为什么：三道缺口/拼组/采用凭 pageData 定稿；无摘要不编造认领人名
    if _asks_capability_gap_stance(q):
        ans = _compose_capability_gap_stance(fields)
        if ans:
            return ans

    # 为什么：问句点名控件（含热路径/live smoke）→ DOM/目录定稿，禁独立手写导航特例
    seek = _compose_control_seek_from_page(q, fields, raw)
    if seek:
        return seek

    # 全站画面定向：在哪 / 怎么用（purpose+DOM 即可，不要求每页写 can）
    if is_where_am_i_question(q):
        ans = _compose_where_am_i(fields, raw)
        if ans:
            return ans

    if is_screen_howto_question(q) and not _has_any(q, _INTENT_CUES["next_step"]):
        if not _has_any(q, _WHERE_CUES) and not _has_any(q, _HARM_CUES):
            composed = _compose_screen_howto_from_page(fields, raw)
            if composed:
                return composed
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


_FIELD_OBS_WRITE_TOPIC: Tuple[str, ...] = (
    "观察草稿",
    "现场观察",
    "坐旁边看",
    "坐旁边",
)

_FIELD_OBS_WRITE_ASK: Tuple[str, ...] = (
    "写什么",
    "填什么",
    "要写",
    "写哪些",
    "哪些字段",
    "字段",
    "有什么作用",
    "写了有什么",
    "写了后",
    "草稿要",
)


def _asks_field_obs_write(question: str) -> bool:
    """是否在问观察草稿「写什么 / 有什么作用」。

    Args:
        question: 用户问句。
    """
    q = (question or "").strip()
    if not q:
        return False
    if not any(t in q for t in _FIELD_OBS_WRITE_TOPIC):
        return False
    return any(a in q for a in _FIELD_OBS_WRITE_ASK)


def _asks_clarify_button(question: str, dialogue: str = "") -> bool:
    """是否在问「智能澄清」按钮做什么。

    Args:
        question: 用户问句。
        dialogue: 近轮会话（可含「智能澄清」供「这个功能」指代）。
    """
    q = (question or "").strip()
    if not q:
        return False
    ask = any(
        a in q
        for a in (
            "做什么",
            "是什么",
            "干什么",
            "有什么用",
            "怎么用",
            "如何用",
            "作用",
            "干嘛",
            "干啥",
        )
    )
    if not ask:
        return False
    blob = f"{dialogue}\n{q}"
    if "智能澄清" in blob:
        return True
    # 本句显式说「澄清」才认，避免会话里其它「澄清」误触
    return "澄清" in q


def _asks_clarify_vs_submit(question: str, dialogue: str = "") -> bool:
    """是否在问智能澄清能否与提交/重新诊断合并。

    Args:
        question: 用户问句（可含「这个功能」指代）。
        dialogue: 近轮会话（「这个功能」→ 智能澄清）。
    """
    q = (question or "").strip()
    if not q:
        return False
    merge = any(
        m in q
        for m in (
            "整合",
            "合并",
            "合到一起",
            "合在一起",
            "合成一个",
            "做成一个",
            "放到一起",
        )
    )
    if not merge:
        return False
    blob = f"{dialogue}\n{q}"
    has_submit = "提交诊断" in q or "重新诊断" in q
    has_clarify = "智能澄清" in blob or "澄清" in q
    # 「这个功能…跟提交诊断整合」：本句有提交/重诊 + 会话曾提智能澄清，或本句点名澄清
    if has_submit and has_clarify:
        return True
    if has_submit and any(d in q for d in ("这个功能", "这个按钮", "它")):
        return True
    return has_clarify and has_submit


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


def _dedupe_button_labels(raw: str) -> List[str]:
    """从地图/顶栏抽按钮并去重。"""
    seen: set = set()
    out: List[str] = []
    for lb in _map_button_labels(raw or ""):
        if not lb or lb in seen:
            continue
        seen.add(lb)
        out.append(lb)
    return out


def _cite_action_buttons(labels: List[str], *, limit: int = 6) -> List[str]:
    """优先点名操作钮；不足时补其它可见钮（避免只剩「刷新」）。"""
    action_keys = (
        "Run",
        "Enqueue",
        "刷新",
        "Cancel",
        "匹配",
        "排队",
        "match",
        "job",
        "保存",
        "提交",
        "生成",
        "新建",
        "导入",
        "确认",
        "忽略",
    )
    actionish = [lb for lb in labels if any(x in lb for x in action_keys)]
    if len(actionish) >= min(2, limit):
        return actionish[:limit]
    rest = [lb for lb in labels if lb not in actionish]
    return (actionish + rest)[:limit]


def _compose_where_am_i(fields: Dict[str, str], raw: str = "") -> str:
    """拼「我在哪个画面」：页名/路由/目的 + 可选页签/runner。

    Args:
        fields: pageData + page_context 合并字段。
        raw: 原始 pageData（可选附可见钮）。
    """
    label = _field_any(
        fields,
        "页名",
        "label",
        "当前页签名",
        "tabTitle",
    )
    route = _field_any(fields, "路由", "route")
    purpose = _field_any(
        fields,
        "本页目的",
        "purpose",
        "本页做什么",
        "what",
        "本页说明",
        "screen",
    )
    if not (label or route or purpose):
        return ""
    tab = _field_any(fields, "当前页签", "selectedTab")
    # tabTitle 若已当页名则不再重复
    tab_title = _field_any(fields, "当前页签名", "tabTitle")
    if tab_title and tab_title == label:
        tab_title = ""
    runner = _field_any(fields, "runner 名", "runnerTitle", "当前 runner", "selectedRunner")
    lines: List[str] = []
    if label:
        head = f"你在「{label}」"
    elif route:
        head = f"你在路由 {route}"
    else:
        head = "你在当前打开页"
    if tab_title:
        head += f"，页签「{tab_title}」"
    elif tab and tab != label:
        head += f"，页签「{tab}」"
    if runner:
        head += f"，runner「{runner}」"
    lines.append(head + "。")
    if route and label:
        lines.append(f"路由：{route}")
    if purpose:
        lines.append(f"本页目的：{purpose}")
    cite = _cite_action_buttons(_dedupe_button_labels(raw), limit=4)
    if cite:
        lines.append("本屏可见：" + "、".join(f"「{x}」" for x in cite) + "。")
    return "\n".join(lines).strip()


# 问句别名 → DOM 按钮子串（不是操作说明书；只用于在按钮里 seek）
_CONTROL_SEEK_ALIASES: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = (
    (
        ("热路径", "live smoke", "live holdout", "run live smoke", "live 冒烟"),
        ("live smoke", "Run live smoke"),
    ),
    (
        ("match-only", "fixture smoke", "夹具 smoke", "夹具冒烟"),
        ("match-only", "fixture smoke"),
    ),
)

# 热路径按钮常驻页签名（目录命中用；禁手写「高级 →」路径）
_LIVE_SMOKE_TAB_HINTS: Tuple[str, ...] = ("小朱 Regression", "xiaozhu regression")


def _catalog_tab_parts(catalog: str) -> List[str]:
    """拆本页目录为页签名列表。"""
    return [p.strip() for p in re.split(r"[、,，/|]", catalog or "") if p.strip()]


def _find_catalog_tab(catalog: str, needles: Tuple[str, ...]) -> Optional[str]:
    """目录中是否有与 needle 同名/包含的页签。"""
    return next(
        (
            part
            for part in _catalog_tab_parts(catalog)
            if any(n.lower() in part.lower() for n in needles if n)
        ),
        None,
    )


def control_needles_from_question(question: str) -> List[str]:
    """从问句抽出要在 DOM/目录里寻找的控件子串（公开给知识门禁复用）。

    Args:
        question: 用户问句。
    """
    q = (question or "").strip()
    if not q:
        return []
    ql = q.lower()
    out: List[str] = []
    seen: set = set()
    for aliases, needles in _CONTROL_SEEK_ALIASES:
        if any(a.lower() in ql or a in q for a in aliases):
            for n in needles:
                key = n.lower()
                if key not in seen:
                    seen.add(key)
                    out.append(n)
    for m in re.finditer(r"[「\"']([^」\"']{2,40})[」\"']", q):
        tok = m.group(1).strip()
        if tok and tok.lower() not in seen:
            seen.add(tok.lower())
            out.append(tok)
    # 「小朱 Regression在哪里」无引号也要能定位目录页签
    if any(k in q for k in ("在哪", "哪里", "哪个页签", "哪个tab", "哪个 Tab")):
        for hint in _LIVE_SMOKE_TAB_HINTS:
            if hint.lower() in ql or hint in q:
                if hint.lower() not in seen:
                    seen.add(hint.lower())
                    out.append(hint)
    return out


def _compose_control_seek_from_page(
    question: str, fields: Dict[str, str], raw: str = ""
) -> str:
    """通用：问句点名 → 本屏按钮或本页目录页签；禁整表灌目录、禁「未见页签却让再找自己」。

    Args:
        question: 用户问句。
        fields: pageData 字段。
        raw: 原始 payload。
    """
    q = (question or "").strip()
    if not control_needles_from_question(q):
        return ""
    catalog = str(_field_any(fields, "本页目录", "guideCatalog") or "")
    route = str(_field_any(fields, "路由", "route") or "")
    purpose = str(
        _field_any(fields, "本页目的", "purpose", "screen", "页名", "label") or ""
    )
    # 无页面锚点时不定稿（避免离页通识题误走控件 seek）
    if not (route or purpose or catalog or (raw or "").strip()):
        return ""
    labels = _dedupe_button_labels(raw or "")
    ql = q.lower()
    groups: List[Tuple[str, ...]] = []
    seen_g: set = set()
    for aliases, needles in _CONTROL_SEEK_ALIASES:
        if any(a.lower() in ql or a in q for a in aliases):
            key = tuple(n.lower() for n in needles)
            if key not in seen_g:
                seen_g.add(key)
                groups.append(needles)
    for m in re.finditer(r"[「\"']([^」\"']{2,40})[」\"']", q):
        tok = m.group(1).strip()
        if not tok:
            continue
        key = (tok.lower(),)
        if key not in seen_g:
            seen_g.add(key)
            groups.append((tok,))
    if any(k in q for k in ("在哪", "哪里", "哪个页签", "哪个tab", "哪个 Tab")):
        for hint in _LIVE_SMOKE_TAB_HINTS:
            if hint.lower() in ql or hint in q:
                key = (hint.lower(),)
                if key not in seen_g:
                    seen_g.add(key)
                    groups.append((hint,))
    if not groups:
        return ""
    lines: List[str] = []
    hit_live = False
    seeking_live = False
    for needles in groups:
        is_live = any("live smoke" in n.lower() for n in needles)
        if is_live:
            seeking_live = True
        found = next(
            (lb for lb in labels if any(n.lower() in lb.lower() for n in needles)),
            None,
        )
        display = next(
            (n for n in needles if n[:1].isupper() and " " in n),
            None,
        ) or max(needles, key=len)
        tab_hit = _find_catalog_tab(catalog, needles)
        if found:
            lines.append(f"本屏可见「{found}」：点它。")
            if "live smoke" in found.lower():
                hit_live = True
            continue
        if tab_hit and not is_live:
            # 目录页签本身（如「小朱 Regression在哪里」）——点名即可，禁「未见再找自己」
            lines.append(f"本页目录可见「{tab_hit}」：点开该页签。")
            continue
        # 找的是按钮：目录提示宿主页签；禁整段目录灌装
        host = tab_hit
        if is_live and not host:
            host = _find_catalog_tab(catalog, _LIVE_SMOKE_TAB_HINTS)
        lines.append(f"本屏未见「{display}」。")
        if host:
            lines.append(f"本页目录有「{host}」：打开后再找「{display}」。")
        elif catalog.strip():
            lines.append(f"本页目录未见可承载「{display}」的同名页签。")
        else:
            lines.append("请到出现该按钮的页签后再问。")
    if seeking_live:
        match = next(
            (
                lb
                for lb in labels
                if "match-only" in lb.lower() or "fixture smoke" in lb.lower()
            ),
            None,
        )
        if match and (hit_live or any("未见" in ln for ln in lines)):
            lines.append(
                f"本屏「{match}」是夹具 smoke（无 LLM），绿≠热路径准、≠准确率。"
            )
    # 去重：已说「目录有 X：打开后再找按钮」则不必再写「目录可见 X：点开」
    deduped: List[str] = []
    hosts_cited = {
        m.group(1)
        for ln in lines
        for m in [re.search(r"本页目录有「([^」]+)」：打开后再找", ln)]
        if m
    }
    for ln in lines:
        m = re.search(r"本页目录可见「([^」]+)」：点开该页签", ln)
        if m and m.group(1) in hosts_cited:
            continue
        deduped.append(ln)
    return "\n".join(deduped).strip()


def _compose_screen_howto_from_page(fields: Dict[str, str], raw: str = "") -> str:
    """画面用法：what/can 优先；否则 purpose + DOM 按钮；皆无则空串。

    Args:
        fields: pageData 解析字段（可含 page_context 并入）。
        raw: 原始 pageData（抽控件 label）。
    """
    what = _field_any(
        fields,
        "本页做什么",
        "what",
        "本页说明",
        "screen",
        "本页目的",
        "purpose",
    )
    can = _field_any(fields, "本页能做什么", "can")
    uniq_labels = _dedupe_button_labels(raw)
    cite = _cite_action_buttons(uniq_labels)
    # 为什么：无 what/can 时须有目的+可见钮才定稿；仅「推理路径怎么改」类仍 None
    if not (what or can):
        return ""
    if not can and not cite:
        # 有 purpose/what 文案但无控件时仍可答「做什么」，避免空操作说明
        if not what:
            return ""
    tab = _field_any(
        fields,
        "当前页签名",
        "tabTitle",
        "页名",
        "label",
        "当前页签",
        "selectedTab",
    )
    why = _field_any(fields, "为什么有这页", "why")
    not_claim = _field_any(fields, "本页不能宣称", "not", "诚实边界", "honesty")
    runner = _field_any(fields, "runner 名", "runnerTitle", "当前 runner", "selectedRunner")
    lines: List[str] = []
    if tab:
        head = f"你在「{tab}」"
        if runner:
            head += f"，当前 runner「{runner}」"
        lines.append(head + "。")
    elif runner:
        lines.append(f"当前 runner「{runner}」。")
    if what:
        lines.append(what if what.startswith("本页") else f"本页目的：{what}")
    if why:
        lines.append(why)
    if can:
        lines.append(f"怎么用：{can}")
    elif cite:
        lines.append(
            "怎么用：点本屏可见控件——"
            + "、".join(f"「{x}」" for x in cite)
            + "。"
        )
    if cite and can:
        lines.append("本屏可见：" + "、".join(f"「{x}」" for x in cite) + "。")
    if not_claim:
        lines.append(f"注意：{not_claim}")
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


def _map_button_labels(raw: str, page_map: Optional[Dict[str, Any]] = None) -> List[str]:
    """从结构化 DOM / 旧文本地图 / 「顶栏按钮」行抽取按钮文案。

    Args:
        raw: pageData 文本（兼容旧客户端）。
        page_map: 结构化 DOM（优先）。
    """
    out: List[str] = []
    from core.apps.digital_human.service.analyze_page import resolve_dom_map

    parsed, _status = resolve_dom_map(page_map, raw or "")
    if parsed:
        for b in parsed.get("buttons") or []:
            if isinstance(b, dict):
                lb = str(b.get("label") or "").strip()
                if lb:
                    out.append(lb)
            elif b:
                out.append(str(b).strip())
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
