"""依据审计员：重查活证据后，由**独立裁决者**出具三态背书。

卫生门（空 citation / 未接线源 id / 重查空）只拦明显不可审；
主裁决 = Ollaya 多轴 typed decide（audit_status + primary_concern +
passable noul + review_risk；证据分栏对齐工厂 HITL）或 clarify 审计模兜底。
非目标：不用人写硬规/overlap 当主裁判；不与出答共用判据表；不改写答文。
入口：``refetch_source`` / ``build_cited_evidence`` / ``run_answer_audit``。
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

_EXCERPT_MAX = 400
_REFETCH_MAX = 480

AuditStatus = str  # trusted | partial | untrusted


def _env_float(name: str, default: float) -> float:
    """读运维阈值；非法则回落默认。

    Args:
        name: 环境变量名。
        default: 默认值。
    """
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass
class Citation:
    """小朱声明的一条依据（正文只来自 refetch，非模型编造）。

    Attributes:
        source_id: 闭集源 id。
        excerpt: 重查截断正文。
        skill: 目录声明的 Skill（可空）。
        excerpt_hash: 摘要哈希，便于对照。
        title: 给人看的源名（与 Provider.title 对齐）。
    """

    source_id: str
    excerpt: str = ""
    skill: str = ""
    excerpt_hash: str = ""
    title: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """序列化为 API/WS 字段。"""
        return {
            "source_id": self.source_id,
            "title": self.title or _source_title(self.source_id),
            "excerpt": self.excerpt[:_EXCERPT_MAX],
            "skill": self.skill,
            "excerpt_hash": self.excerpt_hash,
        }


@dataclass
class AuditCheck:
    """单条审计检查。

    Attributes:
        id: 检查 id。
        ok: 是否通过。
        detail: 短说明。
    """

    id: str
    ok: bool
    detail: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """序列化。"""
        return {"id": self.id, "ok": self.ok, "detail": self.detail}


_CONCERN_LABELS = {
    "none": "无实质问题",
    "wrong_scope": "答错范围（本页近义抢答/跨页未覆盖）",
    "menu_miss": "菜单/创建入口答错",
    "overclaim": "超出重查证据",
    "conflict": "与重查证据冲突",
    "thin_evidence": "重查证据过薄",
    "other": "其他可信度问题",
}


# 策展入库提示（人点「有用」才真正入库；机器只给旁证）
_CURATION_HINTS = {
    "recommend": "建议可策展：依据可背书；点「有用」才入库",
    "caution": "谨慎策展：仅部分可采信或低把握；确认后再点「有用」",
    "avoid": "不建议入库：依据不足或硬冲突；勿直接点「有用」",
}
_SOFT_AUDIT_CONCERNS = frozenset({"overclaim", "thin_evidence", "other"})
_HARD_AUDIT_CONCERNS = frozenset({"wrong_scope", "menu_miss", "conflict"})
_HYGIENE_HARD_CHECK_IDS = frozenset(
    {"citation_exists", "citation_ids", "citation_closed_set", "refetch_nonempty"}
)


@dataclass
class AuditVerdict:
    """用户可见的依据审计结果。

    Attributes:
        status: trusted | partial | untrusted。
        reason: 一句中文理由。
        checks: 检查列表。
        refetch_excerpts: 审计员重查摘要。
        primary_concern: Ollaya 主因（可空）。
        passable_noul: 可采信概率 0–1（可空）。
        risk_score: 误导操作风险分（可空）。
        confidence: 独立裁决把握 0–1（可空；≠通过率）。
        soft_advisory: 低把握弱裁决，勿当硬不可背书。
        curation_suitable: recommend | caution | avoid（进化素材旁证）。
        curation_hint: 给人看的策展一句提示。
    """

    status: AuditStatus = "partial"
    reason: str = ""
    checks: List[AuditCheck] = field(default_factory=list)
    refetch_excerpts: List[Dict[str, str]] = field(default_factory=list)
    primary_concern: str = ""
    passable_noul: Optional[float] = None
    risk_score: Optional[float] = None
    confidence: Optional[float] = None
    soft_advisory: bool = False
    curation_suitable: str = "caution"
    curation_hint: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """序列化为 API/WS 字段。"""
        out: Dict[str, Any] = {
            "status": self.status,
            "reason": self.reason,
            "checks": [c.to_dict() for c in self.checks],
            "refetch_excerpts": list(self.refetch_excerpts),
            "soft_advisory": bool(self.soft_advisory),
            "curation_suitable": self.curation_suitable or "caution",
            "curation_hint": self.curation_hint
            or _CURATION_HINTS.get(self.curation_suitable or "caution", ""),
        }
        if (self.primary_concern or "").strip():
            out["primary_concern"] = self.primary_concern.strip()
            out["concern_label"] = _CONCERN_LABELS.get(
                self.primary_concern.strip(), self.primary_concern.strip()
            )
        if self.passable_noul is not None:
            out["passable_noul"] = self.passable_noul
        if self.risk_score is not None:
            out["risk_score"] = self.risk_score
        if self.confidence is not None:
            out["confidence"] = self.confidence
        return out


def answer_audit_enabled() -> bool:
    """环境开关：默认开；``AIPLAT_ANSWER_AUDIT=0`` 关闭。"""
    return os.getenv("AIPLAT_ANSWER_AUDIT", "1").lower() not in ("0", "false", "no", "off")


def independent_judge_enabled() -> bool:
    """独立裁决（Ollaya 或审计 LLM）：默认开；``AIPLAT_ANSWER_AUDIT_INDEPENDENT=0`` 关。"""
    return os.getenv("AIPLAT_ANSWER_AUDIT_INDEPENDENT", "1").lower() not in (
        "0",
        "false",
        "no",
        "off",
    )


def llm_soft_audit_enabled() -> bool:
    """兼容旧名：等同 ``independent_judge_enabled``（主路径独立裁决，非可选软审）。"""
    # 旧 AIPLAT_ANSWER_AUDIT_LLM_SOFT=1 仍视为开启；默认已开独立裁决
    if os.getenv("AIPLAT_ANSWER_AUDIT_LLM_SOFT", "").lower() in (
        "0",
        "false",
        "no",
        "off",
    ):
        return False
    return independent_judge_enabled()


def audit_judge_mode() -> str:
    """主裁决后端：``ollaya`` | ``auto`` | ``llm``（默认 ollaya）。

    ``ollaya``：只走 Ollaya，失败诚实 unavailable（不偷换成 LLM）。
    ``auto``：Ollaya 优先，失败再 LLM 兜底。
    ``llm``：仅 clarify 审计模。
    """
    raw = (os.getenv("AIPLAT_ANSWER_AUDIT_JUDGE") or "ollaya").strip().lower()
    if raw in ("ollaya", "llm", "auto"):
        return raw
    return "ollaya"


def audit_shadow_enabled() -> bool:
    """对照影子旁路：默认关；``AIPLAT_ANSWER_AUDIT_SHADOW=1`` 才异步投递。

    与主路径独立裁决分离；失败静默。真 HTTP 还须
    ``AIPLAT_DECISION_SHADOW_ENABLED=1`` + ``AIPLAT_DECISION_SHADOW_ENDPOINT``。
    """
    return os.getenv("AIPLAT_ANSWER_AUDIT_SHADOW", "0").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _audit_shadow_include_text() -> bool:
    """是否把短答文/重查摘录入 decision_state（默关）。"""
    return os.getenv("AIPLAT_ANSWER_AUDIT_SHADOW_TEXT", "0").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def build_audit_decision_state(
    *,
    verdict: AuditVerdict,
    answer: str,
    refetch_blob: str,
    question: str = "",
    include_text: bool = False,
    has_brief: bool = False,
    menu_nav: bool = False,
    cited_sources: Optional[Sequence[str]] = None,
) -> str:
    """构造给独立裁决者的 state（角色分栏，对齐工厂 HITL 证据包）。

    Args:
        verdict: 卫生门结果（仅特征，非终裁）。
        answer: 答文。
        refetch_blob: 重查摘要拼接。
        question: 用户问句。
        include_text: 主路径裁决须 True；影子默认可关。
        has_brief: 重查是否含 brief/菜单简报。
        menu_nav: 问句是否为跨页菜单导航。
        cited_sources: 已引用源 id 列表。
    """
    check_bits = []
    for c in (verdict.checks or [])[:8]:
        check_bits.append(f"{c.id}={'ok' if c.ok else 'fail'}")
    cited = [
        str(s or "").strip()
        for s in (cited_sources or [])
        if str(s or "").strip()
    ]
    lines = [
        "task: independent answer audit (typed multi-axis; advisory trust)",
        "do_not_use_commonsense_as_truth",
        "roles: QUESTION | ANSWER UNDER REVIEW | REFETCH EVIDENCE",
        f"hygiene_status={verdict.status}",
        f"has_brief={int(bool(has_brief))}",
        f"menu_nav={int(bool(menu_nav))}",
        f"cited_sources={','.join(cited[:12]) if cited else 'none'}",
        f"answer_len={len(answer or '')}",
        f"refetch_len={len(refetch_blob or '')}",
        "checks=" + (";".join(check_bits) if check_bits else "none"),
    ]
    if include_text or _audit_shadow_include_text():
        lines.append("QUESTION:\n" + _clip(question or "(empty)", 300))
        lines.append(
            "ANSWER UNDER REVIEW:\n" + _clip(answer or "(empty)", 900)
        )
        lines.append(
            "REFETCH EVIDENCE:\n"
            + _clip(refetch_blob or "(empty — no refetch excerpts)", 1400)
        )
    elif (question or "").strip():
        lines.append("question=" + _clip(question, 200))
    return "\n".join(lines)


def _source_title(source_id: str) -> str:
    """源 id → 给人看的短标题；未知则回落 id。

    Args:
        source_id: 注册表源 id。
    """
    sid = (source_id or "").strip()
    if not sid:
        return ""
    try:
        from core.apps.digital_human.service.evidence_providers import get_provider

        p = get_provider(sid)
        if p is not None and (p.title or "").strip():
            return str(p.title).strip()
    except Exception:
        logger.debug("source title lookup failed", exc_info=True)
    return sid


def _clip(text: str, n: int) -> str:
    t = (text or "").strip()
    if len(t) <= n:
        return t
    return t[:n].rstrip() + "…"


def _hash_excerpt(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def refetch_source(
    source_id: str,
    *,
    question: str = "",
    page_data: str = "",
    brief: str = "",
    constitution: str = "",
    page_map: Optional[Dict[str, Any]] = None,
    focus_labels: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """按已接线源 id 独立重查短摘。

    Args:
        source_id: 注册表内源 id。
        question: 用户问句（知识摘录用）。
        page_data: 本轮 pageData 文本。
        brief: 平台简报文本。
        constitution: 兼容旧调用；不再作为权威通道。
        page_map: 结构化 DOM。
        focus_labels: 理解层勾选字段。

    Returns:
        ok / excerpt / skipped / note。
    """
    _ = constitution
    from core.apps.digital_human.service.evidence_providers import refetch_provider

    return refetch_provider(
        source_id,
        question=question,
        page_data=page_data,
        brief=brief,
        excerpt_max=_EXCERPT_MAX,
        page_map=page_map,
        focus_labels=list(focus_labels or []) or None,
    )


def build_cited_evidence(
    sources: Sequence[str],
    *,
    question: str = "",
    page_data: str = "",
    brief: str = "",
    constitution: str = "",
    page_map: Optional[Dict[str, Any]] = None,
    focus_labels: Optional[Sequence[str]] = None,
) -> List[Citation]:
    """按选源计划构建依据包（citation 正文只来自 refetch）。

    Args:
        sources: LookupPlan.sources。
        question: 用户问句。
        page_data: pageData。
        brief: 简报。
        constitution: 心智卡。
        page_map: 结构化 DOM。
        focus_labels: 理解层勾选字段。
    """
    from core.apps.digital_human.service.lookup_plan import validate_sources

    out: List[Citation] = []
    for sid in validate_sources(list(sources)):
        hit = refetch_source(
            sid,
            question=question,
            page_data=page_data,
            brief=brief,
            constitution=constitution,
            page_map=page_map,
            focus_labels=focus_labels,
        )
        if hit.get("skipped"):
            continue
        ex = str(hit.get("excerpt") or "")
        out.append(
            Citation(
                source_id=sid,
                excerpt=ex,
                skill=str(hit.get("skill") or ""),
                excerpt_hash=_hash_excerpt(ex) if ex else "",
                title=_source_title(sid),
            )
        )
    return out


def append_citation_footer(answer: str, citations: Sequence[Citation]) -> str:
    """答文末追加一行溯源（中文源名，不贴长摘）。

    Args:
        answer: 答文。
        citations: 依据列表。
    """
    ans = (answer or "").rstrip()
    titles: List[str] = []
    seen = set()
    for c in citations:
        if not c.source_id:
            continue
        title = (c.title or "").strip() or _source_title(c.source_id)
        if not title or title in seen:
            continue
        seen.add(title)
        titles.append(title)
        if len(titles) >= 4:
            break
    if not titles:
        return ans
    tail = ans[-100:] if ans else ""
    if "溯源：" in tail or "依据：" in tail:
        return ans
    line = "溯源：" + "、".join(titles)
    return f"{ans}\n{line}" if ans else line


def _maybe_enqueue_audit_shadow(
    *,
    question: str,
    answer: str,
    verdict: AuditVerdict,
    refetch_blob: str,
) -> None:
    """可选异步对照影子（默关）；不 await、不改主路径 verdict。

    Args:
        question: 问句。
        answer: 答文。
        verdict: 当前裁决结果。
        refetch_blob: 重查摘要。
    """
    if not audit_shadow_enabled():
        return
    try:
        from core.harness.decision_shadow import get_shadow_dispatcher

        payload = {
            "kind": "answer_audit_tri_state",
            "trigger": "answer_audit",
            "query_hash": _hash_excerpt((question or "")[:200]),
            "rule_status": verdict.status,
            "options": ["trusted", "partial", "untrusted"],
            "answer_len": len(answer or ""),
            "refetch_len": len(refetch_blob or ""),
            "checks": [c.to_dict() for c in verdict.checks[:8]],
            "decision_state": build_audit_decision_state(
                verdict=verdict,
                answer=answer,
                refetch_blob=refetch_blob,
                question=question,
                include_text=True,
            ),
        }
        get_shadow_dispatcher().try_enqueue(payload)
    except Exception:
        logger.debug("answer_audit shadow enqueue skipped", exc_info=True)


def _hygiene_gate(
    citations: Sequence[Citation],
    refetch_rows: List[Dict[str, Any]],
) -> AuditVerdict:
    """卫生门：只拦不可审形态；不产出 trusted（终裁交给独立裁决者）。

    Args:
        citations: 依据声明。
        refetch_rows: 独立重查行。
    """
    checks: List[AuditCheck] = []
    refetch_excerpts = [
        {
            "source_id": str(r.get("source_id") or ""),
            "title": _source_title(str(r.get("source_id") or "")),
            "excerpt": _clip(str(r.get("excerpt") or ""), _REFETCH_MAX),
        }
        for r in refetch_rows
        if r.get("source_id")
    ]

    if not citations:
        return AuditVerdict(
            status="untrusted",
            reason="无可背书的依据声明",
            checks=[AuditCheck("citation_exists", False, "citations empty")],
            refetch_excerpts=refetch_excerpts,
        )

    illegal = [c for c in citations if not c.source_id]
    checks.append(
        AuditCheck(
            "citation_ids",
            ok=len(illegal) == 0,
            detail="ok" if not illegal else "blank source_id",
        )
    )
    if illegal:
        return AuditVerdict(
            status="untrusted",
            reason="依据源 id 为空，不可背书",
            checks=checks,
            refetch_excerpts=refetch_excerpts,
        )

    non_empty = [r for r in refetch_rows if str(r.get("excerpt") or "").strip()]
    ratio = (len(non_empty) / max(1, len(refetch_rows))) if refetch_rows else 0.0
    ratio_fail = _env_float("AIPLAT_ANSWER_AUDIT_NONEMPTY_FAIL", 0.25)
    checks.append(
        AuditCheck(
            "refetch_nonempty",
            ok=ratio >= ratio_fail,
            detail=f"nonempty_ratio={ratio:.2f}",
        )
    )
    if ratio < ratio_fail:
        return AuditVerdict(
            status="untrusted",
            reason="重查依据不足，不可背书",
            checks=checks,
            refetch_excerpts=refetch_excerpts,
        )

    # 卫生通过：占位 partial，等待独立裁决覆盖
    return AuditVerdict(
        status="partial",
        reason="卫生门通过，待独立裁决",
        checks=checks,
        refetch_excerpts=refetch_excerpts,
    )


def _reconcile_audit_axes(
    choice: AuditStatus,
    *,
    concern: str,
    passable_noul: Optional[float],
    risk_score: Optional[float],
    menu_nav: bool,
) -> Tuple[AuditStatus, str, str]:
    """轻量轴一致性（终裁仍以 Ollaya 为主；仅纠明显矛盾）。

    Args:
        choice: Ollaya audit_status。
        concern: primary_concern。
        passable_noul: 可采信 noul。
        risk_score: 风险分。
        menu_nav: 是否菜单导航题。

    Returns:
        ``(status, concern, note_suffix)``。
    """
    c = (concern or "").strip() or "other"
    status: AuditStatus = choice
    notes: List[str] = []
    hard = _HARD_AUDIT_CONCERNS
    soft = _SOFT_AUDIT_CONCERNS
    if status == "trusted" and c in hard:
        status = "untrusted" if c == "menu_miss" else "partial"
        notes.append(f"concern={c}→{status}")
    elif status == "trusted" and c in soft:
        status = "partial"
        notes.append(f"concern={c}→partial")
    if status == "trusted" and c not in ("", "none"):
        # trusted 必须 none；否则降 partial
        if c != "none":
            status = "partial"
            notes.append(f"trusted_with_{c}→partial")
    if status in ("partial", "untrusted") and c in ("", "none"):
        c = "menu_miss" if menu_nav else "other"
        notes.append(f"none→{c}")
    if (
        status == "trusted"
        and passable_noul is not None
        and float(passable_noul) < 0.45
    ):
        status = "partial"
        notes.append(f"passable={passable_noul:.2f}→partial")
    if (
        status != "untrusted"
        and risk_score is not None
        and float(risk_score) >= 0.72
    ):
        status = "untrusted" if menu_nav or c in hard else "partial"
        notes.append(f"risk={risk_score:.2f}→{status}")
    if status == "trusted":
        c = "none"
    return status, c, ";".join(notes)


def _hygiene_hard_failed(checks: Sequence[AuditCheck]) -> bool:
    """卫生门硬失败（无引用/非法源/重查空）→ 不可作进化素材。

    Args:
        checks: 审计检查列表。
    """
    for c in checks or []:
        if not isinstance(c, AuditCheck):
            continue
        if c.id in _HYGIENE_HARD_CHECK_IDS and not c.ok:
            return True
    return False


def apply_audit_curation_policy(
    verdict: AuditVerdict,
    *,
    confidence: Optional[float] = None,
) -> AuditVerdict:
    """弱裁决降级 + 策展旁证（≠自动入库；人点「有用」才进样本）。

    Args:
        verdict: 已有审计结果。
        confidence: Ollaya/LLM 把握；未传则用 ``verdict.confidence``。
    """
    if not isinstance(verdict, AuditVerdict):
        return verdict
    conf = confidence if confidence is not None else verdict.confidence
    try:
        conf_f = float(conf) if conf is not None else None
    except (TypeError, ValueError):
        conf_f = None
    concern = str(verdict.primary_concern or "").strip()
    hygiene_fail = _hygiene_hard_failed(verdict.checks)
    soft = False
    status = str(verdict.status or "partial")
    # 低把握 + 软主因 + 卫生未硬挂：勿当硬「不可背书」
    if (
        not hygiene_fail
        and status in ("partial", "untrusted")
        and conf_f is not None
        and conf_f < 0.4
        and concern in _SOFT_AUDIT_CONCERNS | {"", "none"}
    ):
        soft = True
        if status == "untrusted":
            status = "partial"
    # 硬主因 + 高把握才维持 untrusted 的「不建议入库」
    if hygiene_fail:
        suitable = "avoid"
    elif status == "trusted" and not soft:
        suitable = "recommend"
    elif status == "untrusted" and not soft:
        suitable = "avoid"
    else:
        suitable = "caution"
    reason = str(verdict.reason or "")
    if soft and "低把握" not in reason:
        tip = "独立裁决把握偏低，仅作参考，非硬不可背书。"
        reason = f"{reason} · {tip}".strip(" ·") if reason else tip
    return AuditVerdict(
        status=status,  # type: ignore[arg-type]
        reason=reason,
        checks=list(verdict.checks),
        refetch_excerpts=list(verdict.refetch_excerpts),
        primary_concern=verdict.primary_concern,
        passable_noul=verdict.passable_noul,
        risk_score=verdict.risk_score,
        confidence=conf_f,
        soft_advisory=soft,
        curation_suitable=suitable,
        curation_hint=_CURATION_HINTS[suitable],
    )


def _try_ollaya_judge(
    *,
    question: str,
    answer: str,
    hygiene: AuditVerdict,
    refetch_blob: str,
    has_brief: bool = False,
    menu_nav: bool = False,
    cited_sources: Optional[Sequence[str]] = None,
) -> Optional[Dict[str, Any]]:
    """经平台 ``independent_decide`` 调 Ollaya 多轴裁决；失败返回 None。

    Args:
        question: 问句。
        answer: 答文。
        hygiene: 卫生门结果。
        refetch_blob: 重查摘要。
        has_brief: 是否含 brief。
        menu_nav: 是否菜单导航题。
        cited_sources: 引用源。

    Returns:
        ``status/note/primary_concern/passable_noul/risk_score``；失败为 None。
    """
    try:
        from core.harness.decision_shadow import independent_decide

        scored = independent_decide(
            kind="answer_audit_tri_state",
            trigger="answer_audit",
            decision_state=build_audit_decision_state(
                verdict=hygiene,
                answer=answer,
                refetch_blob=refetch_blob,
                question=question,
                include_text=True,
                has_brief=has_brief,
                menu_nav=menu_nav,
                cited_sources=cited_sources,
            ),
            options=["trusted", "partial", "untrusted"],
            query_hash=_hash_excerpt((question or "")[:200]),
            extra={
                "rule_status": hygiene.status,
                "has_brief": has_brief,
                "menu_nav": menu_nav,
            },
        )
        if not scored.get("ok"):
            logger.debug("ollaya audit judge drop=%s", scored.get("drop_reason"))
            return None
        choice = str(scored.get("shadow_choice") or "").strip()
        if choice not in ("trusted", "partial", "untrusted"):
            return None
        concern = str(scored.get("primary_concern") or "").strip()
        pn: Optional[float] = None
        rs: Optional[float] = None
        try:
            if scored.get("passable_noul") is not None:
                pn = float(scored.get("passable_noul"))
        except (TypeError, ValueError):
            pn = None
        try:
            if scored.get("risk_score") is not None:
                rs = float(scored.get("risk_score"))
        except (TypeError, ValueError):
            rs = None
        status, concern, recon = _reconcile_audit_axes(
            choice,  # type: ignore[arg-type]
            concern=concern,
            passable_noul=pn,
            risk_score=rs,
            menu_nav=menu_nav,
        )
        label = _CONCERN_LABELS.get(concern, concern)
        bits = [f"concern={concern}({label})" if concern else ""]
        if pn is not None:
            bits.append(f"passable={pn:.2f}")
        if rs is not None:
            bits.append(f"risk={rs:.2f}")
        conf_f: Optional[float] = None
        conf = scored.get("confidence")
        try:
            if conf is not None:
                conf_f = float(conf)
                bits.append(f"confidence={conf_f:.2f}")
        except (TypeError, ValueError):
            conf_f = None
        if recon:
            bits.append(recon)
        note = " ".join(b for b in bits if b).strip()
        return {
            "status": status,
            "note": note,
            "primary_concern": concern,
            "passable_noul": pn,
            "risk_score": rs,
            "confidence": conf_f,
            "raw_choice": choice,
        }
    except Exception:
        logger.debug("ollaya audit judge failed", exc_info=True)
    return None


def build_independent_judge_prompt(question: str, answer: str, refetch_blob: str) -> str:
    """拼独立审计员 prompt（正文经 prompt_loader；可单测规则句，不调 LLM）。

    Args:
        question: 用户问句。
        answer: 待审答文。
        refetch_blob: 重查摘要文本。

    Returns:
        完整 user prompt 字符串。
    """
    from core.harness.utils.prompt_loader import _sync_resolve

    return _sync_resolve(
        "dh-answer-audit-judge",
        question=_clip(question, 300),
        refetch_blob=_clip(refetch_blob, 1200),
        answer=_clip(answer, 800),
    )


async def _llm_independent_judge(
    question: str,
    answer: str,
    refetch_blob: str,
    *,
    llm_generate: Any = None,
    session_id: str = "",
    menu_nav: bool = False,
) -> Optional[Dict[str, Any]]:
    """独立审计 LLM 兜底（clarify）；输出对齐 Ollaya 多轴。

    Args:
        question: 问句。
        answer: 答文。
        refetch_blob: 重查摘要。
        llm_generate: 测试可注入。
        session_id: 会话 ID（走 MemoryManager/PromptAssembler 标准链）。
        menu_nav: 是否菜单导航题（轴一致性）。

    Returns:
        与 ``_try_ollaya_judge`` 同形 dict；解析失败为 None。
    """
    if not (answer or "").strip() or not (refetch_blob or "").strip():
        return None
    prompt = build_independent_judge_prompt(question, answer, refetch_blob)
    try:
        if llm_generate is None:
            from core.api.core_facade import best_model_for_purpose, sys_llm_generate

            model_name = best_model_for_purpose("clarify")
            # 为什么：独立裁判非澄清对话；走 slim，禁止 skip_claude_md（NORM-INJECT-001）
            result = await sys_llm_generate(
                None,
                [{"role": "user", "content": prompt}],
                model_name=model_name,
                temperature=0.0,
                max_tokens=220,
                purpose="clarify",
                session_id=(session_id or "").strip() or None,
                inject_context=False,
                gate_mode="minimal",  # minimal-ok: independent judge
                trace_context={"source": "answer_audit", "purpose": "clarify"},
            )
        else:
            result = await llm_generate(prompt)
        content = (
            result.get("content", "")
            if isinstance(result, dict)
            else str(getattr(result, "content", "") or result)
        )
        raw = (content or "").strip()
        m = re.search(r"\{[\s\S]*\}", raw)
        if not m:
            return None
        import json

        data = json.loads(m.group(0))
        st = str((data or {}).get("status") or "").strip()
        if st not in ("trusted", "partial", "untrusted"):
            return None
        concern = str((data or {}).get("primary_concern") or "").strip()
        # 兼容旧单字段 JSON：仅 status/reason
        if not concern:
            concern = "none" if st == "trusted" else "other"
        note = str((data or {}).get("reason") or "").strip()
        pn: Optional[float] = None
        rs: Optional[float] = None
        try:
            if (data or {}).get("passable") is not None:
                pn = float((data or {}).get("passable"))
        except (TypeError, ValueError):
            pn = None
        try:
            if (data or {}).get("review_risk") is not None:
                rs = float((data or {}).get("review_risk"))
        except (TypeError, ValueError):
            rs = None
        status, concern, recon = _reconcile_audit_axes(
            st,  # type: ignore[arg-type]
            concern=concern,
            passable_noul=pn,
            risk_score=rs,
            menu_nav=menu_nav,
        )
        label = _CONCERN_LABELS.get(concern, concern)
        bits = [f"concern={concern}({label})" if concern else ""]
        if pn is not None:
            bits.append(f"passable={pn:.2f}")
        if rs is not None:
            bits.append(f"risk={rs:.2f}")
        if note:
            bits.append(note)
        if recon:
            bits.append(recon)
        return {
            "status": status,
            "note": " ".join(b for b in bits if b).strip(),
            "primary_concern": concern,
            "passable_noul": pn,
            "risk_score": rs,
            "raw_choice": st,
        }
    except Exception:
        logger.debug("audit independent llm judge failed", exc_info=True)
    return None


# 兼容旧测试名
async def _llm_soft_overreach(
    answer: str,
    refetch_blob: str,
    *,
    llm_generate: Any = None,
) -> Optional[AuditStatus]:
    """兼容旧入口；委托独立 LLM 裁决。"""
    judged = await _llm_independent_judge(
        "", answer, refetch_blob, llm_generate=llm_generate
    )
    if judged is None:
        return None
    st = str(judged.get("status") or "")
    return st if st in ("trusted", "partial", "untrusted") else None


async def run_answer_audit(
    *,
    question: str,
    answer: str,
    citations: Sequence[Citation],
    page_data: str = "",
    brief: str = "",
    constitution: str = "",
    llm_generate: Any = None,
    skip_llm: bool = False,
    page_map: Optional[Dict[str, Any]] = None,
    session_id: str = "",
) -> AuditVerdict:
    """重查活证据后由独立裁决者出具三态。

    Args:
        question: 用户问句。
        answer: 小朱最终答文。
        citations: 依据声明（source_id；excerpt 不信任为真值）。
        page_data: pageData。
        brief: 简报。
        constitution: 兼容旧调用；非权威。
        llm_generate: 测试可注入独立裁决。
        skip_llm: 跳过独立裁决（仅卫生门；测试用）。
        page_map: 结构化 DOM。
        session_id: 会话 ID（独立裁决 LLM 走标准链）。
    """
    from core.apps.digital_human.service.lookup_plan import catalog_ids

    try:
        bad = [
            c.source_id
            for c in citations
            if c.source_id and c.source_id not in catalog_ids()
        ]
        if bad:
            return apply_audit_curation_policy(
                AuditVerdict(
                    status="untrusted",
                    reason="依据含未接线源，不可背书",
                    checks=[
                        AuditCheck("citation_closed_set", False, ",".join(bad[:6]))
                    ],
                )
            )

        refetch_rows: List[Dict[str, Any]] = []
        for c in citations:
            hit = refetch_source(
                c.source_id,
                question=question,
                page_data=page_data,
                brief=brief,
                constitution=constitution,
                page_map=page_map,
            )
            refetch_rows.append(
                {
                    "source_id": c.source_id,
                    "excerpt": hit.get("excerpt") or "",
                    "ok": hit.get("ok"),
                    "skipped": hit.get("skipped"),
                    "note": hit.get("note") or "",
                }
            )

        hygiene = _hygiene_gate(citations, refetch_rows)
        blob = "\n".join(
            str(r.get("excerpt") or "")
            for r in refetch_rows
            if str(r.get("excerpt") or "").strip()
        )

        # 为什么：菜单题缺 brief 记检查项，但仍交给多轴裁决（规则不抢 Ollaya）
        menu_nav_missing_brief = False
        cited_ids = {
            str(c.source_id or "").strip()
            for c in citations
            if str(c.source_id or "").strip()
        }
        has_brief = "brief" in cited_ids
        menu_nav = False
        try:
            from core.apps.digital_human.service.platform_status_brief import (
                asks_menu_navigation,
            )

            menu_nav = asks_menu_navigation(question)
            if menu_nav and not has_brief and hygiene.status != "untrusted":
                menu_nav_missing_brief = True
                hygiene = AuditVerdict(
                    status=hygiene.status,
                    reason=hygiene.reason,
                    checks=list(hygiene.checks)
                    + [
                        AuditCheck(
                            "menu_nav_needs_brief",
                            False,
                            "cited=" + ",".join(sorted(cited_ids)[:6]),
                        )
                    ],
                    refetch_excerpts=list(hygiene.refetch_excerpts),
                )
        except Exception:
            logger.debug("menu_nav audit gate skipped", exc_info=True)

        # 仅卫生硬失败（空 citation / 非法源 / 重查空）才跳过独立裁决
        if hygiene.status == "untrusted" and not menu_nav_missing_brief:
            hygiene = apply_audit_curation_policy(hygiene)
            _maybe_enqueue_audit_shadow(
                question=question,
                answer=answer,
                verdict=hygiene,
                refetch_blob=blob,
            )
            return hygiene

        mode = audit_judge_mode()
        do_judge = (not skip_llm) and independent_judge_enabled()
        judged: Optional[AuditStatus] = None
        judge_note = ""
        judge_via = ""
        judge_concern = ""
        judge_passable: Optional[float] = None
        judge_risk: Optional[float] = None
        judge_confidence: Optional[float] = None

        if do_judge:
            want_ollaya = mode in ("auto", "ollaya")
            want_llm = mode in ("auto", "llm")
            if want_ollaya:
                ollaya_hit = _try_ollaya_judge(
                    question=question,
                    answer=answer,
                    hygiene=hygiene,
                    refetch_blob=blob,
                    has_brief=has_brief,
                    menu_nav=menu_nav,
                    cited_sources=sorted(cited_ids),
                )
                if ollaya_hit:
                    judged = str(ollaya_hit.get("status") or "")  # type: ignore[assignment]
                    if judged not in ("trusted", "partial", "untrusted"):
                        judged = None
                    judge_note = str(ollaya_hit.get("note") or "")
                    judge_concern = str(ollaya_hit.get("primary_concern") or "")
                    judge_passable = ollaya_hit.get("passable_noul")  # type: ignore[assignment]
                    judge_risk = ollaya_hit.get("risk_score")  # type: ignore[assignment]
                    try:
                        if ollaya_hit.get("confidence") is not None:
                            judge_confidence = float(ollaya_hit.get("confidence"))  # type: ignore[arg-type]
                    except (TypeError, ValueError):
                        judge_confidence = None
                    judge_via = "ollaya"
            if judged is None and want_llm:
                llm_hit = await _llm_independent_judge(
                    question,
                    answer,
                    blob,
                    llm_generate=llm_generate,
                    session_id=session_id,
                    menu_nav=menu_nav,
                )
                if llm_hit:
                    judged = str(llm_hit.get("status") or "")  # type: ignore[assignment]
                    if judged not in ("trusted", "partial", "untrusted"):
                        judged = None
                    judge_note = str(llm_hit.get("note") or "")
                    judge_concern = str(llm_hit.get("primary_concern") or "")
                    judge_passable = llm_hit.get("passable_noul")  # type: ignore[assignment]
                    judge_risk = llm_hit.get("risk_score")  # type: ignore[assignment]
                    judge_via = "llm"

        # 缺 brief 的菜单题：裁决不可用时不得假绿
        if (
            menu_nav_missing_brief
            and judged not in ("trusted", "partial", "untrusted")
        ):
            judged = "untrusted"
            judge_concern = judge_concern or "menu_miss"
            judge_note = judge_note or "跨页菜单题未引用简报/菜单源，不可背书"
            judge_via = judge_via or "hygiene"
        elif menu_nav_missing_brief and judged == "trusted":
            judged = "untrusted"
            judge_concern = "menu_miss"
            judge_note = (judge_note + " ;" if judge_note else "") + (
                "menu_nav_missing_brief→untrusted"
            )

        if judged in ("trusted", "partial", "untrusted"):
            canned = {
                "trusted": "独立裁决：重查依据足以背书",
                "partial": "独立裁决：部分可采信",
                "untrusted": "独立裁决：不可背书",
            }[judged]
            reason = judge_note or canned
            if judge_concern:
                cl = _CONCERN_LABELS.get(judge_concern, judge_concern)
                if cl and cl not in reason:
                    reason = f"{canned} · 主因：{cl}" + (
                        f"（{judge_note}）" if judge_note else ""
                    )
            extra_checks = [
                AuditCheck(
                    "independent_judge",
                    judge_via in ("ollaya", "llm"),
                    judge_via or "ok",
                ),
                AuditCheck(
                    "judge_analysis",
                    True,
                    _clip(reason, 240),
                ),
            ]
            if judge_concern:
                extra_checks.append(
                    AuditCheck(
                        "primary_concern",
                        judge_concern == "none",
                        judge_concern,
                    )
                )
            if judge_passable is not None:
                extra_checks.append(
                    AuditCheck(
                        "passable_noul",
                        True,
                        f"{float(judge_passable):.2f}",
                    )
                )
            if judge_risk is not None:
                extra_checks.append(
                    AuditCheck(
                        "review_risk",
                        float(judge_risk) < 0.72,
                        f"{float(judge_risk):.2f}",
                    )
                )
            verdict = AuditVerdict(
                status=judged,
                reason=reason,
                checks=list(hygiene.checks) + extra_checks,
                refetch_excerpts=list(hygiene.refetch_excerpts),
                primary_concern=judge_concern,
                passable_noul=(
                    float(judge_passable) if judge_passable is not None else None
                ),
                risk_score=float(judge_risk) if judge_risk is not None else None,
                confidence=judge_confidence,
            )
        elif skip_llm or not do_judge:
            verdict = AuditVerdict(
                status="partial",
                reason="独立裁决已跳过，仅卫生门",
                checks=list(hygiene.checks)
                + [AuditCheck("independent_judge", False, "skipped")],
                refetch_excerpts=list(hygiene.refetch_excerpts),
            )
        else:
            verdict = AuditVerdict(
                status="partial",
                reason="独立裁决暂不可用",
                checks=list(hygiene.checks)
                + [AuditCheck("independent_judge", False, "unavailable")],
                refetch_excerpts=list(hygiene.refetch_excerpts),
            )

        verdict = apply_audit_curation_policy(
            verdict, confidence=judge_confidence
        )
        _maybe_enqueue_audit_shadow(
            question=question,
            answer=answer,
            verdict=verdict,
            refetch_blob=blob,
        )
        return verdict
    except Exception as e:
        logger.warning("run_answer_audit failed: %s", e)
        return apply_audit_curation_policy(
            AuditVerdict(
                status="partial",
                reason="审计暂不可用",
                checks=[AuditCheck("audit_error", False, str(e)[:120])],
            )
        )


def unavailable_verdict(reason: str = "审计暂不可用") -> AuditVerdict:
    """审计关闭或异常时的占位。

    Args:
        reason: 展示给用户的短理由。
    """
    return apply_audit_curation_policy(
        AuditVerdict(
            status="partial",
            reason=reason,
            checks=[AuditCheck("audit_skipped", False, reason)],
        )
    )


def verdict_to_dict(v: Optional[AuditVerdict]) -> Dict[str, Any]:
    """安全序列化 AuditVerdict。

    Args:
        v: 审计结果；None 时回落 unavailable_verdict。
    """
    if v is None:
        return unavailable_verdict().to_dict()
    return v.to_dict()
