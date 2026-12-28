"""小朱答链辅助：理解 AskSpec、核对是否答到所问。

非目标：不替代害操作 hard / 进化口令；不开放 CRAG；
不靠答面中文口癖（「未见」「下一步」等）做核对闸。
入口：``understand_ask`` / ``verify_answer`` / ``format_*``；Skill ``answer_verify`` 委托本模块。
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

AskType = str  # howto | fields | status | next_step | concept | other

_FIELD_CUES = (
    "什么字段",
    "要什么字段",
    "需要什么字段",
    "哪些字段",
    "表头",
    "实体资料",
    "知识图实体",
    "什么样的知识图",
    "资料要什么",
    "文档里需要",
    "文档需要什么",
    "数据要什么",
)
_HOWTO_CUES = (
    "怎么操作",
    "如何操作",
    "怎么用",
    "如何用",
    "怎么点",
    "点哪里",
    "怎么看",
    "哪里看",
    "在哪看",
    "看不懂",
    "这个画面",
)
_STOP_CUES = ("终止", "取消构建", "取消流水线", "停止构建", "停掉", "怎么停", "如何停", "如何终止", "怎么终止")
_NEXT_CUES = ("下一步", "下面怎么", "接下来", "然后怎么", "然后呢")
_STATUS_CUES = (
    "做完了吗",
    "完成了吗",
    "有没有",
    "是否已",
    "进度",
    "多少个",
    "做到",
    "什么程度",
    "到哪了",
    "做到哪",
    "状态",
    "卡住",
    "卡死",
    "暂停",
    "在做什么",
    "系统在做",
    "还在跑",
    "一直在",
)
_CONCEPT_CUES = ("是什么", "什么意思", "区别", "为什么叫")
# Skill Observation 被当成终答的泄漏标记
_PAGE_ANALYSIS_LEAK_MARKERS = ("【析页结果】",)
# 结构阈值（非业务常量）：答文里的 N≥n / 成功率≥x 须落在证据「允许字段」上
_THRESHOLD_LORE_RE = re.compile(
    r"N\s*[≥>=]\s*\d+|成功率\s*[≥>=]\s*0?\.\d+",
    re.IGNORECASE,
)
# pageData 契约字段名（与前端 PAGE_FIELD_LABELS / evidence pin 对齐；动作以字段值为准）
_EVIDENCE_ACTION_FIELDS = ("应用工厂下一步", "工厂如何停止")
_EVIDENCE_STATUS_FIELDS = (
    "工厂状态一行",
    "当前卡住阶段",
    "当前 hop 实况",
    "当前项目阶段",
    "当前项目",
)
# 可被脏数据污染；有 ACTION 字段时不得单独当作对题依据
_EVIDENCE_SECONDARY_FIELDS = ("当前卡住原因",)


def _is_stop_ask(question: str) -> bool:
    """是否在问如何终止/停止构建。

    Args:
        question: 用户问句。
    """
    q = question or ""
    if any(c in q for c in _STOP_CUES):
        return True
    return ("终止" in q or "停止" in q or "停掉" in q) and (
        "怎么" in q or "如何" in q or "怎样" in q
    )


def parse_evidence_fields(evidence: str) -> Dict[str, str]:
    """从「标签: 值；…」证据摘解析字段（不认业务词表）。

    Args:
        evidence: 本轮证据文本。
    """
    out: Dict[str, str] = {}
    raw = (evidence or "").strip()
    if not raw:
        return out
    for part in re.split(r"[；;\n]+", raw):
        chunk = part.strip()
        if not chunk:
            continue
        if ":" in chunk:
            lab, _, val = chunk.partition(":")
        elif "：" in chunk:
            lab, _, val = chunk.partition("：")
        else:
            continue
        lab = lab.strip()
        val = val.strip()
        if lab and val:
            out[lab] = val
    return out


def _field_val(fields: Dict[str, str], *names: str) -> str:
    """按候选标签取第一个非空字段值。

    Args:
        fields: 解析后的证据字段。
        names: 标签候选。
    """
    for n in names:
        v = (fields.get(n) or "").strip()
        if v:
            return v
    return ""


def _content_overlap(answer: str, field_val: str, *, min_hits: int = 1) -> bool:
    """答文是否对齐某证据字段值（子串或实词命中）。

    Args:
        answer: 模型回复。
        field_val: 证据字段值。
        min_hits: 最少命中实词数。
    """
    ans = answer or ""
    val = (field_val or "").strip()
    if not ans or not val:
        return False
    if val[:32] in ans:
        return True
    toks = re.findall(r"[\u4e00-\u9fff]{2,}|\d+%?|[A-Za-z_]{3,}", val)
    # 过短虚词不计入命中
    skip = {"当前", "请先", "或者", "可以", "项目", "阶段", "本页", "先点"}
    toks = [t for t in toks if t not in skip][:16]
    if not toks:
        return False
    hits = sum(1 for t in toks if t in ans)
    need = max(1, min(min_hits, max(1, len(toks) // 4)))
    return hits >= need


def _evidence_field_snip(evidence: str, *field_names: str, max_len: int = 160) -> str:
    """取出证据中某契约字段的值片段（降级念字段，不写死业务话术）。

    Args:
        evidence: 证据原文。
        field_names: 字段标签候选。
        max_len: 截断长度。
    """
    fields = parse_evidence_fields(evidence)
    val = _field_val(fields, *field_names)
    if not val:
        return ""
    return val[:max_len].split("；")[0].strip()


def _evidence_relevance_gaps(
    answer: str,
    evidence: str,
    *,
    ask_type: str,
    user_ask: str = "",
    evidence_focus: Optional[Sequence[str]] = None,
) -> List[str]:
    """对题闸：优先对齐理解契约 evidence_focus；否则回退动作/状态字段。

    Args:
        answer: 模型回复。
        evidence: 本轮证据文本。
        ask_type: AskSpec.ask_type。
        user_ask: 用户问句。
        evidence_focus: 理解层勾选的字段标签。
    """
    if ask_type not in ("status", "next_step", "howto"):
        return []
    if _is_stop_ask(user_ask):
        return []
    ans = answer or ""
    fields = parse_evidence_fields(evidence)
    if not fields:
        return []

    focus = [str(x).strip() for x in (evidence_focus or []) if str(x).strip()]
    focus_vals = [v for v in (_field_val(fields, name) for name in focus) if v]

    action_val = _field_val(fields, *_EVIDENCE_ACTION_FIELDS)
    status_blob = " ".join(
        _field_val(fields, name) for name in _EVIDENCE_STATUS_FIELDS
    ).strip()
    secondary = _field_val(fields, *_EVIDENCE_SECONDARY_FIELDS)

    for m in _THRESHOLD_LORE_RE.finditer(ans):
        span = m.group(0)
        in_focus = any(span in v for v in focus_vals)
        in_action = bool(action_val and span in action_val)
        in_status = bool(status_blob and span in status_blob)
        in_secondary = bool(secondary and span in secondary)
        in_any_field = any(span in v for v in fields.values())
        if not in_any_field and span not in (evidence or ""):
            return [
                "对题闸：答文中的门槛数字未出现在证据字段中，请只念本页实况字段"
            ]
        if (
            (focus_vals or action_val)
            and not in_focus
            and not in_action
            and not in_status
            and in_secondary
        ):
            return [
                "对题闸：请对齐理解勾选的证据字段或动作字段，勿只念次要字段门槛数字"
            ]

    if focus_vals and ask_type in ("status", "next_step"):
        if any(_content_overlap(ans, v) for v in focus_vals):
            return []
        if ask_type == "status" and status_blob and _content_overlap(ans, status_blob):
            if any(k in ans for k in ("下一步", "卡点", "续跑", "才能", "须")):
                return [
                    "对题闸：谈到下一步/卡点时须对齐理解勾选的 evidence_focus 字段"
                ]
            return []
        return ["对题闸：请对齐本轮理解勾选的证据字段（evidence_focus）再答"]

    if ask_type not in ("status", "next_step"):
        return []
    if not action_val:
        return []
    if _content_overlap(ans, action_val):
        return []
    if ask_type == "status" and status_blob and _content_overlap(ans, status_blob):
        if any(k in ans for k in ("下一步", "卡点", "续跑", "才能", "须")):
            return [
                f"对题闸：谈到下一步/卡点时须对齐证据「{_EVIDENCE_ACTION_FIELDS[0]}」"
            ]
        return []
    if secondary and _content_overlap(ans, secondary) and not _content_overlap(
        ans, action_val
    ):
        return [
            f"对题闸：请对齐证据「{_EVIDENCE_ACTION_FIELDS[0]}」，"
            f"勿只复述「{_EVIDENCE_SECONDARY_FIELDS[0]}」"
        ]
    if ask_type == "next_step":
        return [f"对题闸：请对齐证据「{_EVIDENCE_ACTION_FIELDS[0]}」的要点再答"]
    return [
        f"对题闸：请对齐证据「{_EVIDENCE_ACTION_FIELDS[0]}」或状态实况字段，勿念错字段"
    ]


@dataclass
class AskSpec:
    """理解阶段产出：问句意图与核对约束。

    Attributes:
        ask_type: 粗意图类型。
        user_ask: 用户原问。
        interpreted_ask: 理解复述（用户到底要什么）。
        evidence_focus: 本轮应优先对齐的证据字段标签。
        need_domain_schema: 是否须读域 YAML 契约。
        need_page_facts: 是否须紧扣本页实况。
        must_cover_hints: 核对线索词（兼容旧路径）。
        evidence_field_tokens: 证据中的字段名。
    """

    ask_type: AskType = "other"
    user_ask: str = ""
    interpreted_ask: str = ""
    evidence_focus: List[str] = field(default_factory=list)
    need_domain_schema: bool = False
    need_page_facts: bool = False
    must_cover_hints: List[str] = field(default_factory=list)
    evidence_field_tokens: List[str] = field(default_factory=list)


def is_page_analysis_leak(answer: str) -> bool:
    """答文是否整段粘贴了析页 Observation（禁止当作用户终答）。

    Args:
        answer: 模型或 Skill 原文。
    """
    ans = (answer or "").strip()
    if not ans:
        return False
    if any(m in ans for m in _PAGE_ANALYSIS_LEAK_MARKERS):
        return True
    # 无标题但复制了析页模板骨架
    if ans.startswith("仅根据问时 DOM") and "建议动作" in ans:
        return True
    if "建议动作：" in ans and "反模式：" in ans and "标题：" in ans:
        return True
    return False


def _labels_by_zone(
    page_map: Optional[Dict[str, Any]],
) -> Tuple[List[str], List[str]]:
    """从 page_map 拆出主区 / 顶栏按钮 label。

    Args:
        page_map: 结构化 DOM。

    Returns:
        (main_labels, toolbar_labels)。
    """
    main: List[str] = []
    toolbar: List[str] = []
    if not isinstance(page_map, dict):
        return main, toolbar
    seen_m: set = set()
    seen_t: set = set()
    for row in page_map.get("buttons") or []:
        if not isinstance(row, dict):
            continue
        lab = str(row.get("label") or "").strip()
        if not lab:
            continue
        zone = str(row.get("zone") or "").strip().lower()
        if zone == "toolbar":
            if lab not in seen_t:
                seen_t.add(lab)
                toolbar.append(lab)
        else:
            if lab not in seen_m:
                seen_m.add(lab)
                main.append(lab)
    return main, toolbar


def understand_ask(question: str, page_data: str = "") -> AskSpec:
    """从问句与页面上下文解析 AskSpec。

    Args:
        question: 用户问句。
        page_data: 本轮 pageData 文本。
    """
    q = (question or "").strip()
    page = page_data or ""
    spec = AskSpec(user_ask=q[:200])

    if any(c in q for c in _FIELD_CUES):
        spec.ask_type = "fields"
        spec.need_domain_schema = True
        spec.need_page_facts = True
        spec.must_cover_hints = ["字段", "必填", "表头"]
        return spec

    # 终止/停止：howto，诚实降级须点名「无终止钮」或 factoryStopHint
    if _is_stop_ask(q):
        spec.ask_type = "howto"
        spec.need_page_facts = True
        spec.must_cover_hints = ["终止", "停止", "重新构建", "全部清空"]
        return spec

    # 进度+下一步同句：以 next_step 为主（须点名主操作），status 线索留给 must_cover
    if any(c in q for c in _NEXT_CUES):
        spec.ask_type = "next_step"
        spec.need_page_facts = True
        spec.must_cover_hints = ["下一步", "继续", "先"]
        return spec

    # 为什么：管理端「在哪里创建/新建」走菜单简报，勿锁死本页 DOM
    try:
        from core.apps.digital_human.service.platform_status_brief import (
            asks_menu_navigation,
        )

        if asks_menu_navigation(q):
            spec.ask_type = "howto"
            spec.need_page_facts = False
            hints = ["菜单", "侧边栏", "新建"]
            if any(k in q for k in ("团队", "Teams", "teams")):
                hints.append("Teams")
            spec.must_cover_hints = hints
            return spec
    except Exception:
        # noqa: import/optional — 简报模块不可用时回落后续 howto 启发
        logging.getLogger(__name__).debug(
            "asks_menu_navigation unavailable", exc_info=True
        )

    if any(c in q for c in _HOWTO_CUES) or (
        ("怎么" in q or "如何" in q) and any(x in q for x in ("页", "画面", "按钮"))
    ):
        spec.ask_type = "howto"
        spec.need_page_facts = True
        return spec

    if any(c in q for c in _STATUS_CUES):
        spec.ask_type = "status"
        spec.need_page_facts = True
        return spec

    if any(c in q for c in _CONCEPT_CUES):
        spec.ask_type = "concept"
        if "域" in page or "当前域" in page or "从文档" in page:
            spec.need_domain_schema = (
                "本体" in q or "知识图" in q or "字段" in q
            )
        return spec

    if ("资料" in q or "数据" in q or "上传" in q) and (
        "知识图" in page or "从文档生成" in page or "本域必填" in page
    ):
        spec.ask_type = "fields"
        spec.need_domain_schema = True
        spec.need_page_facts = True
        return spec

    return spec


def should_force_knowledge(spec: AskSpec) -> bool:
    """是否应强制拉受控知识摘录。

    Args:
        spec: 理解结果。
    """
    return bool(spec.need_domain_schema or spec.ask_type in ("fields", "concept"))


def format_ask_for_prompt(spec: AskSpec) -> str:
    """把 AskSpec 写成短指令（Skill/自检用）；骨架经 prompt_loader。

    Args:
        spec: 理解结果。
    """
    from core.harness.utils.prompt_loader import _sync_resolve

    interpreted = (spec.interpreted_ask or spec.user_ask or "").strip()
    focus_line = ""
    if spec.evidence_focus:
        focus_line = (
            "优先证据字段（必须对齐其值）: "
            + "、".join(spec.evidence_focus[:6])
            + "\n"
        )
    type_extra = ""
    if spec.ask_type == "fields":
        type_extra = "字段题: 点名证据里的 snake_case 字段名。\n"
    elif spec.ask_type == "howto":
        type_extra = "操作题: 以 DOM/page_map 控件 label 为准。\n"
    stop_line = ""
    if _is_stop_ask(spec.user_ask or ""):
        stop_line = (
            f"终止题: 若证据有「{_EVIDENCE_ACTION_FIELDS[1]}」须照实念该字段值；"
            "勿把「全部清空」说成温和停止。\n"
        )
    tokens_line = ""
    if spec.evidence_field_tokens:
        sample = "、".join(spec.evidence_field_tokens[:12])
        tokens_line = f"证据字段名（作答应覆盖其中若干）: {sample}\n"
    return _sync_resolve(
        "dh-answer-chain-ask",
        ask_type=spec.ask_type or "other",
        user_ask=spec.user_ask or "（空）",
        interpreted_ask=interpreted or "（空）",
        focus_line=focus_line,
        type_extra=type_extra,
        stop_line=stop_line,
        tokens_line=tokens_line,
    )


def extract_field_tokens_from_evidence(evidence: str) -> List[str]:
    """从知识摘录中抽出疑似字段标识符（委托共用抽取）。

    Args:
        evidence: 证据文本。
    """
    from core.apps.digital_human.service.evidence_excerpt import extract_field_tokens

    return extract_field_tokens(evidence)


def verify_answer(
    answer: str,
    spec: AskSpec,
    *,
    evidence: str = "",
    page_map: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, List[str]]:
    """核对回复是否覆盖 AskSpec；返回 (ok, gaps)。

    闸门只认结构证据（字段 token / DOM label），不认答面中文口癖。

    Args:
        answer: 模型回复。
        spec: 理解结果。
        evidence: 本轮证据文本。
        page_map: 结构化 DOM（howto 控件优先）。
    """
    from core.apps.digital_human.service.evidence_excerpt import (
        extract_dom_labels,
        extract_field_tokens,
    )

    ans = (answer or "").strip()
    gaps: List[str] = []
    if not ans:
        return False, ["回复为空"]

    # 为什么：Skill Observation 原样出口会「过闸」却未答所问；须先于 label 命中检测。
    if is_page_analysis_leak(ans):
        gaps.append(
            "答文疑似整段粘贴【析页结果】/Skill Observation；"
            "请用人话先答所问，再点名主区控件，禁止复述析页模板"
        )
        return False, gaps

    rel_gaps = _evidence_relevance_gaps(
        ans,
        evidence or "",
        ask_type=spec.ask_type,
        user_ask=spec.user_ask or "",
        evidence_focus=list(spec.evidence_focus or []),
    )
    if rel_gaps:
        return False, rel_gaps

    tokens = list(spec.evidence_field_tokens) or extract_field_tokens(evidence)
    labels = extract_dom_labels(evidence or "", limit=24, page_map=page_map)
    main_labs, toolbar_labs = _labels_by_zone(page_map)
    # page_map 优先；无 zone 信息时回退证据文本里的 label 列表
    prefer_main = main_labs or [
        lab for lab in labels if lab not in set(toolbar_labs)
    ]
    stop_ask = _is_stop_ask(spec.user_ask or "")

    if spec.ask_type == "fields":
        if tokens:
            hits = sum(1 for t in tokens if t in ans)
            need = 1 if len(tokens) < 3 else min(2, len(tokens))
            if hits < need:
                gaps.append(
                    f"未点名证据中的必填字段（至少 {need} 个），例如: "
                    + "、".join(tokens[:8])
                )
        else:
            # 无 token：须明示无据（短答即可），不匹配「字段/必填」汉字口癖
            if len(ans) > 80:
                gaps.append("证据无必填字段标识，回复过长且未说明读不到契约")
        return (len(gaps) == 0), gaps

    if spec.ask_type in ("next_step", "howto"):
        page_fact_hit = bool(
            spec.need_page_facts
            and evidence
            and any(
                k in ans
                for k in (
                    "下一步",
                    "开始构建",
                    "未构建",
                    "阶段",
                    "进度",
                    "通过率",
                )
            )
            and any(
                k in (evidence or "")
                for k in ("下一步", "开始构建", "projectCount", "阶段", "draftDesc")
            )
        )
        # 终止题：念 factoryStopHint / 无终止钮即可过闸，勿逼点「开始构建」
        if stop_ask and any(
            k in ans
            for k in ("终止", "停止", "重新构建", "全部清空", "无「终止", "未见「终止")
        ):
            page_fact_hit = True
        if prefer_main:
            main_hits = sum(1 for lab in prefer_main if lab in ans)
            toolbar_only = (
                main_hits < 1
                and toolbar_labs
                and any(lab in ans for lab in toolbar_labs)
            )
            if toolbar_only and not page_fact_hit:
                gaps.append(
                    "勿只点名顶栏；请点名主区控件，例如: "
                    + "、".join(prefer_main[:8])
                )
            elif main_hits < 1 and not page_fact_hit:
                gaps.append(
                    "未点名本屏主区控件，例如: " + "、".join(prefer_main[:8])
                )
        elif labels:
            hits = sum(1 for lab in labels if lab in ans)
            if hits < 1 and not page_fact_hit:
                gaps.append(
                    "未点名本屏可见控件，例如: " + "、".join(labels[:8])
                )
        elif len(ans) < 8:
            gaps.append("操作说明过短且无控件证据")
        return (len(gaps) == 0), gaps

    if spec.ask_type == "status":
        # 进度题：须有数字/阶段实况，或诚实未见；禁止只推顶栏
        status_ok = any(
            x in ans
            for x in (
                "未",
                "已",
                "进度",
                "阶段",
                "个",
                "0",
                "1",
                "2",
                "3",
                "4",
                "5",
                "6",
                "7",
                "8",
                "9",
                "未见",
                "构建",
                "完成",
                "暂停",
                "跑中",
                "卡住",
                "hop",
                "Hop",
            )
        )
        if toolbar_labs and prefer_main:
            if any(lab in ans for lab in toolbar_labs) and not any(
                lab in ans for lab in prefer_main
            ):
                if not status_ok:
                    gaps.append(
                        "进度答复勿只推顶栏；请用本页实况或主区控件，例如: "
                        + "、".join(prefer_main[:6])
                    )
        if not status_ok and len(ans) < 12:
            gaps.append("进度答复过短且未给出本页数字/阶段实况")
        return (len(gaps) == 0), gaps

    if len(ans) < 4:
        gaps.append("回复过短")
    return (len(gaps) == 0), gaps


def format_verify_retry_gap(gaps: Sequence[str]) -> str:
    """把核对缺口写成重试附加指令（骨架经 prompt_loader）。

    Args:
        gaps: verify_answer 的缺口列表。
    """
    if not gaps:
        return ""
    from core.harness.utils.prompt_loader import _sync_resolve

    body = "；".join(str(g) for g in gaps if str(g).strip())
    return _sync_resolve(
        "dh-answer-verify-retry",
        gaps_body=body,
        action_field=_EVIDENCE_ACTION_FIELDS[0],
        status_field=_EVIDENCE_STATUS_FIELDS[0],
    ).strip()


def honesty_fallback(
    spec: AskSpec, *, evidence: str = "", page_map: Optional[Dict[str, Any]] = None
) -> str:
    """核对仍失败时的诚实降级文案。

    Args:
        spec: 理解结果。
        evidence: 本轮证据；howto 有控件 label 时点名可见钮，避免空「答不到」。
        page_map: 结构化 DOM。
    """
    if spec.ask_type == "fields":
        return (
            "按现有证据我没能整理出可用的必填字段。"
            "请确认已选对业务域，或换个问法后再问。"
        )
    if spec.ask_type in ("howto", "next_step", "status"):
        from core.apps.digital_human.service.evidence_excerpt import extract_dom_labels

        stop_ask = _is_stop_ask(spec.user_ask or "")
        ev = evidence or ""
        if stop_ask:
            # 优先念契约字段值，避免只罗列按钮却答不到「如何终止」
            snip = _evidence_field_snip(ev, "工厂如何停止", "factoryStopHint")
            if snip:
                return snip
            return (
                "按现有证据，本页未见终止说明字段。"
                "请刷新本页实况后再问；勿把「全部清空」当作温和停止。"
            )

        # 状态/下一步：优先念理解勾选字段，否则念契约动作/状态字段
        if spec.ask_type in ("status", "next_step"):
            if spec.evidence_focus:
                snip = _evidence_field_snip(ev, *list(spec.evidence_focus))
                if snip:
                    return snip
            snip = _evidence_field_snip(ev, *_EVIDENCE_ACTION_FIELDS)
            if snip:
                return snip
            status_snip = _evidence_field_snip(ev, *_EVIDENCE_STATUS_FIELDS)
            if status_snip:
                return f"按现有证据：{status_snip}"

        main_labs, _toolbar = _labels_by_zone(page_map)
        labels = main_labs or extract_dom_labels(
            evidence or "", limit=8, page_map=page_map
        )
        if labels:
            return (
                "按现有证据，本屏主区可见控件包括："
                + "、".join(f"「{x}」" for x in labels[:6])
                + "。请结合本页进度实况操作；若还不够，请刷新本页实况后再问。"
            )
    return "按现有证据我答不到你这句所问的点；请换个问法或先刷新本页实况。"


def run_verify_bundle(
    *,
    question: str,
    answer: str,
    page_data: str = "",
    evidence: str = "",
    page_map: Optional[Dict[str, Any]] = None,
    ask_spec: Optional[AskSpec] = None,
) -> Dict[str, Any]:
    """Skill 入口：理解 + 核对，返回结构化结果。

    Args:
        question: 用户问句。
        answer: 待核回复。
        page_data: 页面上下文。
        evidence: 技能取证文本。
        page_map: 结构化 DOM。
        ask_spec: 本轮锁定 AskSpec（优先；来自 consult_turn_plan）。
    """
    # 为什么：与管道 turn_plan 意图必须同源，禁止再跑一遍 understand_ask 打架。
    spec = ask_spec if ask_spec is not None else understand_ask(question, page_data)
    tokens = extract_field_tokens_from_evidence(evidence or page_data)
    spec.evidence_field_tokens = tokens
    ev = evidence or page_data
    ok, gaps = verify_answer(answer, spec, evidence=ev, page_map=page_map)
    return {
        "ok": ok,
        "ask_type": spec.ask_type,
        "gaps": gaps,
        "ask_prompt": format_ask_for_prompt(spec),
        "retry_hint": format_verify_retry_gap(gaps) if not ok else "",
        "fallback": honesty_fallback(spec, evidence=ev, page_map=page_map)
        if not ok
        else "",
        "field_tokens": tokens[:20],
        "need_domain_schema": spec.need_domain_schema,
        "force_knowledge": should_force_knowledge(spec),
    }


def should_enforce_answer_verify(
    question: str,
    page_data: str = "",
    *,
    ask_spec: Optional[AskSpec] = None,
) -> bool:
    """热路径是否应对本轮答强制核对（口令/hard 短路外的普通咨询）。

    Args:
        question: 用户问句。
        page_data: 本轮 pageData（影响意图粗判）。
        ask_spec: 锁定 AskSpec；优先于规则粗判。
    """
    spec = ask_spec if ask_spec is not None else understand_ask(question, page_data)
    # other/concept 弱约束仍核对过短；fields/howto/next_step/status 全开
    return spec.ask_type in (
        "fields",
        "howto",
        "next_step",
        "status",
        "concept",
        "other",
    )


def apply_answer_verify_gate(
    *,
    question: str,
    answer: str,
    page_data: str = "",
    evidence: str = "",
    retry_answer: Optional[str] = None,
    page_map: Optional[Dict[str, Any]] = None,
    ask_spec: Optional[AskSpec] = None,
) -> Dict[str, Any]:
    """出答后强制核对：首轮失败可用 retry_answer 再核一次，仍失败则诚实降级。

    非目标：不替代 hard/口令短路；不二次调用 LLM（由调用方提供 retry_answer）。

    Args:
        question: 用户问句。
        answer: 首轮回复。
        page_data: 页面上下文。
        evidence: 取证文本（缺省用 page_data）。
        retry_answer: 调用方按 retry_hint 重答后的第二稿；None 表示不做重试核。
        page_map: 结构化 DOM。
        ask_spec: 本轮锁定 AskSpec（与 prompt 同源）。

    Returns:
        dict: final_answer / ok / gaps / used_fallback / retried / ask_type / retry_hint。
    """
    first = run_verify_bundle(
        question=question,
        answer=answer,
        page_data=page_data,
        evidence=evidence,
        page_map=page_map,
        ask_spec=ask_spec,
    )
    if first.get("ok"):
        return {
            "final_answer": answer,
            "ok": True,
            "gaps": [],
            "used_fallback": False,
            "retried": False,
            "ask_type": first.get("ask_type"),
            "retry_hint": "",
        }

    if retry_answer is not None:
        second = run_verify_bundle(
            question=question,
            answer=retry_answer,
            page_data=page_data,
            evidence=evidence,
            page_map=page_map,
            ask_spec=ask_spec,
        )
        if second.get("ok"):
            return {
                "final_answer": retry_answer,
                "ok": True,
                "gaps": [],
                "used_fallback": False,
                "retried": True,
                "ask_type": second.get("ask_type"),
                "retry_hint": "",
            }
        return {
            "final_answer": str(second.get("fallback") or first.get("fallback") or ""),
            "ok": False,
            "gaps": list(second.get("gaps") or first.get("gaps") or []),
            "used_fallback": True,
            "retried": True,
            "ask_type": second.get("ask_type"),
            "retry_hint": str(first.get("retry_hint") or ""),
        }

    return {
        "final_answer": str(first.get("fallback") or ""),
        "ok": False,
        "gaps": list(first.get("gaps") or []),
        "used_fallback": True,
        "retried": False,
        "ask_type": first.get("ask_type"),
        "retry_hint": str(first.get("retry_hint") or ""),
    }
