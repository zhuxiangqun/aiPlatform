"""小朱答链辅助：理解 AskSpec、核对是否答到所问。

非目标：不替代害操作 hard / 进化口令；不开放 CRAG；
不靠答面中文口癖（「未见」「下一步」等）做核对闸。
入口：``understand_ask`` / ``verify_answer`` / ``format_*``；Skill ``answer_verify`` 委托本模块。
"""
from __future__ import annotations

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
)
_CONCEPT_CUES = ("是什么", "什么意思", "区别", "为什么叫")
# Skill Observation 被当成终答的泄漏标记
_PAGE_ANALYSIS_LEAK_MARKERS = ("【析页结果】",)


@dataclass
class AskSpec:
    """理解阶段产出：问句意图与核对约束。

    Attributes:
        ask_type: 粗意图类型。
        user_ask: 压缩后的用户所问。
        need_domain_schema: 是否须读域 YAML 契约。
        need_page_facts: 是否须紧扣本页实况。
        must_cover_hints: 核对线索词。
        evidence_field_tokens: 证据中的字段名。
    """

    ask_type: AskType = "other"
    user_ask: str = ""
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

    # 进度+下一步同句：以 next_step 为主（须点名主操作），status 线索留给 must_cover
    if any(c in q for c in _NEXT_CUES):
        spec.ask_type = "next_step"
        spec.need_page_facts = True
        spec.must_cover_hints = ["下一步", "继续", "先"]
        return spec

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
    """把 AskSpec 写成短指令（Skill/自检用）。

    Args:
        spec: 理解结果。
    """
    lines = [
        "=== 答链·理解（须先答到所问）===",
        f"意图类型: {spec.ask_type}",
        f"用户所问: {spec.user_ask or '（空）'}",
    ]
    if spec.ask_type == "fields":
        lines.append(
            "要求: 根据证据中的字段标识作答；点名证据里的 snake_case 字段名。"
        )
    elif spec.ask_type == "next_step":
        lines.append("要求: 只给本屏可见控件/实况能支撑的下一步；勿背整条流水线。")
    elif spec.ask_type == "howto":
        lines.append(
            "要求: 以页面地图/DOM 控件 label 为准说明怎么点；"
            "控件目录以 DOM 为准；证据无 label 时说明无据。"
        )
    elif spec.ask_type == "status":
        lines.append("要求: 用本页/简报数字或是否完成作答。")
    if spec.evidence_field_tokens:
        sample = "、".join(spec.evidence_field_tokens[:12])
        lines.append(f"证据字段名（作答应覆盖其中若干）: {sample}")
    return "\n".join(lines)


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

    tokens = list(spec.evidence_field_tokens) or extract_field_tokens(evidence)
    labels = extract_dom_labels(evidence or "", limit=24, page_map=page_map)
    main_labs, toolbar_labs = _labels_by_zone(page_map)
    # page_map 优先；无 zone 信息时回退证据文本里的 label 列表
    prefer_main = main_labs or [
        lab for lab in labels if lab not in set(toolbar_labs)
    ]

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
    """把核对缺口写成重试附加指令。

    Args:
        gaps: verify_answer 的缺口列表。
    """
    if not gaps:
        return ""
    body = "；".join(str(g) for g in gaps if str(g).strip())
    return (
        "=== 答链·核对未通过（必须改正）===\n"
        f"缺口: {body}\n"
        "请只根据证据中的字段名/主区控件名重答；"
        "禁止空概念科普；禁止整段粘贴【析页结果】；勿只推顶栏按钮。"
    )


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
