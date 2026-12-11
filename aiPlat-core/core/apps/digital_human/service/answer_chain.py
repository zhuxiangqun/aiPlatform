"""小朱答链辅助：理解 AskSpec、核对是否答到所问。

非目标：不替代害操作 hard / 进化口令；不开放 CRAG。
入口：``understand_ask`` / ``verify_answer`` / ``format_*``；Skill ``answer_verify`` 委托本模块。
"""
from __future__ import annotations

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
_NEXT_CUES = ("下一步", "下面怎么", "接下来", "然后怎么", "然后呢")
_STATUS_CUES = ("做完了吗", "完成了吗", "有没有", "是否已", "进度", "多少个")
_CONCEPT_CUES = ("是什么", "什么意思", "区别", "为什么叫")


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
            "要求: 根据证据中的域必填字段作答；列出类→字段名；"
            "禁止只讲「对象清单/关系」空概念。用户明确问字段时可念字段名。"
        )
    elif spec.ask_type == "next_step":
        lines.append("要求: 只给本屏/计划的下一步；勿背整条流水线。")
    elif spec.ask_type == "howto":
        lines.append(
            "要求: 以「页面地图JSON」/「顶栏按钮」/「按钮」可见摘为准说明怎么点；"
            "地图里有的控件禁止说未见；勿把答法包当控件目录；地图确实没有再明说未见。"
        )
    elif spec.ask_type == "status":
        lines.append("要求: 用本页/简报数字或是否完成作答。")
    if spec.evidence_field_tokens:
        sample = "、".join(spec.evidence_field_tokens[:12])
        lines.append(f"证据字段名（作答应覆盖其中若干）: {sample}")
    return "\n".join(lines)


def extract_field_tokens_from_evidence(evidence: str) -> List[str]:
    """从知识摘录中抽出疑似字段标识符。

    Args:
        evidence: 证据文本。
    """
    text = evidence or ""
    found = re.findall(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", text)
    out: List[str] = []
    seen = set()
    skip = {
        "object_properties",
        "required_fields",
        "optional_fields",
        "domain_id",
        "reasoning_paths",
    }
    for t in found:
        if t in seen or t in skip:
            continue
        seen.add(t)
        out.append(t)
        if len(out) >= 40:
            break
    return out


def verify_answer(
    answer: str,
    spec: AskSpec,
    *,
    evidence: str = "",
) -> Tuple[bool, List[str]]:
    """核对回复是否覆盖 AskSpec；返回 (ok, gaps)。

    Args:
        answer: 模型回复。
        spec: 理解结果。
        evidence: 本轮证据文本。
    """
    ans = (answer or "").strip()
    gaps: List[str] = []
    if not ans:
        return False, ["回复为空"]

    tokens = list(spec.evidence_field_tokens) or extract_field_tokens_from_evidence(
        evidence
    )

    if spec.ask_type == "fields":
        concept_only = (
            ("对象清单" in ans or "谁属于谁" in ans or "业务对象" in ans)
            and not any(t in ans for t in tokens[:20])
            and "必填" not in ans
            and "字段" not in ans
        )
        if concept_only:
            gaps.append("答成了对象/关系科普，未给出域必填字段名")
        if tokens:
            hits = sum(1 for t in tokens if t in ans)
            need = 1 if len(tokens) < 3 else min(2, len(tokens))
            if hits < need:
                gaps.append(
                    f"未点名证据中的必填字段（至少 {need} 个），例如: "
                    + "、".join(tokens[:8])
                )
        elif "未读到" not in ans and "没有" not in ans and "未能" not in ans:
            if "字段" not in ans and "必填" not in ans:
                gaps.append("证据无必填字段，回复也未说明读不到契约")
        return (len(gaps) == 0), gaps

    if spec.ask_type == "next_step":
        if not any(x in ans for x in ("下一步", "先", "继续", "打开", "点", "去")):
            gaps.append("未给出可执行的下一步")
        return (len(gaps) == 0), gaps

    if spec.ask_type == "howto":
        if len(ans) < 8:
            gaps.append("操作说明过短")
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
        "请只根据事实证据重答用户所问；禁止改口空概念科普。"
    )


def honesty_fallback(spec: AskSpec) -> str:
    """核对仍失败时的诚实降级文案。

    Args:
        spec: 理解结果。
    """
    if spec.ask_type == "fields":
        return (
            "我没能从本域说明书证据里整理出可用的必填字段清单。"
            "请确认已选对业务域，或打开业务说明书查看各类必填字段后再问我。"
        )
    return "按现有证据我答不到你这句所问的点；请换个问法或先刷新本页实况。"


def run_verify_bundle(
    *,
    question: str,
    answer: str,
    page_data: str = "",
    evidence: str = "",
) -> Dict[str, Any]:
    """Skill 入口：理解 + 核对，返回结构化结果。

    Args:
        question: 用户问句。
        answer: 待核回复。
        page_data: 页面上下文。
        evidence: 技能取证文本。
    """
    spec = understand_ask(question, page_data)
    tokens = extract_field_tokens_from_evidence(evidence or page_data)
    spec.evidence_field_tokens = tokens
    ok, gaps = verify_answer(answer, spec, evidence=evidence or page_data)
    return {
        "ok": ok,
        "ask_type": spec.ask_type,
        "gaps": gaps,
        "ask_prompt": format_ask_for_prompt(spec),
        "retry_hint": format_verify_retry_gap(gaps) if not ok else "",
        "fallback": honesty_fallback(spec) if not ok else "",
        "field_tokens": tokens[:20],
        "need_domain_schema": spec.need_domain_schema,
        "force_knowledge": should_force_knowledge(spec),
    }


def should_enforce_answer_verify(question: str, page_data: str = "") -> bool:
    """热路径是否应对本轮答强制核对（口令/hard 短路外的普通咨询）。

    Args:
        question: 用户问句。
        page_data: 本轮 pageData（影响意图粗判）。
    """
    spec = understand_ask(question, page_data)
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
) -> Dict[str, Any]:
    """出答后强制核对：首轮失败可用 retry_answer 再核一次，仍失败则诚实降级。

    非目标：不替代 hard/口令短路；不二次调用 LLM（由调用方提供 retry_answer）。

    Args:
        question: 用户问句。
        answer: 首轮回复。
        page_data: 页面上下文。
        evidence: 取证文本（缺省用 page_data）。
        retry_answer: 调用方按 retry_hint 重答后的第二稿；None 表示不做重试核。

    Returns:
        dict: final_answer / ok / gaps / used_fallback / retried / ask_type / retry_hint。
    """
    first = run_verify_bundle(
        question=question,
        answer=answer,
        page_data=page_data,
        evidence=evidence,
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
