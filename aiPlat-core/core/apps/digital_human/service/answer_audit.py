"""依据审计员：重查活证据后，由**独立裁决者**出具三态背书。

卫生门（空 citation / 未接线源 id / 重查空）只拦明显不可审；
主裁决 = Ollaya（若配置）或 clarify 审计模，输入仅为问句+答文+重查摘。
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


@dataclass
class AuditVerdict:
    """用户可见的依据审计结果。

    Attributes:
        status: trusted | partial | untrusted。
        reason: 一句中文理由。
        checks: 检查列表。
        refetch_excerpts: 审计员重查摘要。
    """

    status: AuditStatus = "partial"
    reason: str = ""
    checks: List[AuditCheck] = field(default_factory=list)
    refetch_excerpts: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """序列化为 API/WS 字段。"""
        return {
            "status": self.status,
            "reason": self.reason,
            "checks": [c.to_dict() for c in self.checks],
            "refetch_excerpts": list(self.refetch_excerpts),
        }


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
    """主裁决后端：``auto`` | ``ollaya`` | ``llm``（默认 auto）。"""
    raw = (os.getenv("AIPLAT_ANSWER_AUDIT_JUDGE") or "auto").strip().lower()
    if raw in ("ollaya", "llm", "auto"):
        return raw
    return "auto"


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
) -> str:
    """构造给独立裁决者的 state（活证据 + 答文）。

    Args:
        verdict: 卫生门结果（仅特征，非终裁）。
        answer: 答文。
        refetch_blob: 重查摘要拼接。
        question: 用户问句。
        include_text: 主路径裁决须 True；影子默认可关。
    """
    check_bits = []
    for c in (verdict.checks or [])[:8]:
        check_bits.append(f"{c.id}={'ok' if c.ok else 'fail'}")
    lines = [
        "task: judge answer trustworthiness vs refetch evidence only",
        "do_not_use_commonsense_as_truth",
        f"hygiene_status={verdict.status}",
        f"answer_len={len(answer or '')}",
        f"refetch_len={len(refetch_blob or '')}",
        "checks=" + (";".join(check_bits) if check_bits else "none"),
    ]
    if (question or "").strip():
        lines.append("question=" + _clip(question, 200))
    if include_text or _audit_shadow_include_text():
        lines.append("answer_clip=" + _clip(answer or "", 800))
        lines.append("refetch_clip=" + _clip(refetch_blob or "", 1200))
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


def _try_ollaya_judge(
    *,
    question: str,
    answer: str,
    hygiene: AuditVerdict,
    refetch_blob: str,
) -> Optional[Tuple[AuditStatus, str]]:
    """同步调用 Ollaya /api/decide 作独立裁决；失败返回 None。

    Args:
        question: 问句。
        answer: 答文。
        hygiene: 卫生门结果。
        refetch_blob: 重查摘要。

    Returns:
        ``(status, 可选分析)``；失败为 None。
    """
    try:
        from core.harness.decision_shadow.client import DecisionClient
        from core.harness.decision_shadow.config import load_decision_shadow_config
        from dataclasses import replace

        cfg = load_decision_shadow_config()
        if not (cfg.endpoint or "").strip():
            return None
        # 主路径裁决：临时 enabled，不依赖影子采样开关
        judge_cfg = replace(cfg, enabled=True, sample_rate=1.0)
        client = DecisionClient(judge_cfg)
        payload = {
            "kind": "answer_audit_tri_state",
            "trigger": "answer_audit",
            "query_hash": _hash_excerpt((question or "")[:200]),
            "rule_status": hygiene.status,
            "options": ["trusted", "partial", "untrusted"],
            "decision_state": build_audit_decision_state(
                verdict=hygiene,
                answer=answer,
                refetch_blob=refetch_blob,
                question=question,
                include_text=True,
            ),
        }
        scored = client.score(payload)
        if not scored.get("ok"):
            logger.debug("ollaya audit judge drop=%s", scored.get("drop_reason"))
            return None
        choice = str(scored.get("shadow_choice") or "").strip()
        if choice in ("trusted", "partial", "untrusted"):
            note = str(
                scored.get("rationale")
                or scored.get("reason")
                or scored.get("explain")
                or ""
            ).strip()
            return choice, note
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
) -> Optional[Tuple[AuditStatus, str]]:
    """独立审计 LLM（clarify）；与出答模 purpose 分离；返回 (三态, 分析) 或 None。

    Args:
        question: 问句。
        answer: 答文。
        refetch_blob: 重查摘要。
        llm_generate: 测试可注入。
        session_id: 会话 ID（走 MemoryManager/PromptAssembler 标准链）。

    Returns:
        ``(status, reason)``；解析失败为 None。
    """
    if not (answer or "").strip() or not (refetch_blob or "").strip():
        return None
    prompt = build_independent_judge_prompt(question, answer, refetch_blob)
    try:
        if llm_generate is None:
            from core.api.core_facade import best_model_for_purpose, sys_llm_generate

            model_name = best_model_for_purpose("clarify")
            result = await sys_llm_generate(
                None,
                [{"role": "user", "content": prompt}],
                model_name=model_name,
                temperature=0.0,
                max_tokens=120,
                purpose="clarify",
                session_id=(session_id or "").strip() or None,
                trace_context={"skip_claude_md": True, "purpose": "clarify"},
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
        if st in ("trusted", "partial", "untrusted"):
            note = str((data or {}).get("reason") or "").strip()
            return st, note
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
    return judged[0]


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
            return AuditVerdict(
                status="untrusted",
                reason="依据含未接线源，不可背书",
                checks=[AuditCheck("citation_closed_set", False, ",".join(bad[:6]))],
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

        if hygiene.status == "untrusted":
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

        if do_judge:
            want_ollaya = mode in ("auto", "ollaya")
            want_llm = mode in ("auto", "llm")
            if want_ollaya:
                ollaya_hit = _try_ollaya_judge(
                    question=question,
                    answer=answer,
                    hygiene=hygiene,
                    refetch_blob=blob,
                )
                if ollaya_hit:
                    judged, judge_note = ollaya_hit
                    judge_via = "ollaya"
            if judged is None and want_llm:
                llm_hit = await _llm_independent_judge(
                    question,
                    answer,
                    blob,
                    llm_generate=llm_generate,
                    session_id=session_id,
                )
                if llm_hit:
                    judged, judge_note = llm_hit
                    judge_via = "llm"

        if judged in ("trusted", "partial", "untrusted"):
            canned = {
                "trusted": "独立裁决：重查依据足以背书",
                "partial": "独立裁决：部分可采信",
                "untrusted": "独立裁决：不可背书",
            }[judged]
            reason = judge_note or canned
            verdict = AuditVerdict(
                status=judged,
                reason=reason,
                checks=list(hygiene.checks)
                + [
                    AuditCheck(
                        "independent_judge",
                        True,
                        judge_via or "ok",
                    ),
                    AuditCheck(
                        "judge_analysis",
                        True,
                        _clip(reason, 240),
                    ),
                ],
                refetch_excerpts=list(hygiene.refetch_excerpts),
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

        _maybe_enqueue_audit_shadow(
            question=question,
            answer=answer,
            verdict=verdict,
            refetch_blob=blob,
        )
        return verdict
    except Exception as e:
        logger.warning("run_answer_audit failed: %s", e)
        return AuditVerdict(
            status="partial",
            reason="审计暂不可用",
            checks=[AuditCheck("audit_error", False, str(e)[:120])],
        )


def unavailable_verdict(reason: str = "审计暂不可用") -> AuditVerdict:
    """审计关闭或异常时的占位。

    Args:
        reason: 展示给用户的短理由。
    """
    return AuditVerdict(
        status="partial",
        reason=reason,
        checks=[AuditCheck("audit_skipped", False, reason)],
    )


def verdict_to_dict(v: Optional[AuditVerdict]) -> Dict[str, Any]:
    """安全序列化 AuditVerdict。

    Args:
        v: 审计结果；None 时回落 unavailable_verdict。
    """
    if v is None:
        return unavailable_verdict().to_dict()
    return v.to_dict()
