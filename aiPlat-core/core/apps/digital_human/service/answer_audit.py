"""依据审计员：重查闭集权威源，对小朱答文做三态背书。

非目标：不另开通识真值；不改写答文；不信任小朱自带 excerpt 为唯一真相。
入口：``refetch_source`` / ``build_cited_evidence`` / ``run_answer_audit``。
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)

_EXCERPT_MAX = 400
_REFETCH_MAX = 300
# code_graph / capability_graph 已由 query_platform_knowledge → system_truth_excerpt 接线
_UNWIRED = frozenset()

AuditStatus = str  # trusted | partial | untrusted


@dataclass
class Citation:
    """小朱声明的一条依据（正文只来自 refetch，非模型编造）。

    Attributes:
        source_id: 闭集源 id。
        excerpt: 重查截断正文。
        skill: 目录声明的 Skill（可空）。
        excerpt_hash: 摘要哈希，便于对照。
    """

    source_id: str
    excerpt: str = ""
    skill: str = ""
    excerpt_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """序列化为 API/WS 字段。"""
        return {
            "source_id": self.source_id,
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


def llm_soft_audit_enabled() -> bool:
    """生成式软审：默认关（P2）；``AIPLAT_ANSWER_AUDIT_LLM_SOFT=1`` 才开。"""
    return os.getenv("AIPLAT_ANSWER_AUDIT_LLM_SOFT", "0").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def audit_shadow_enabled() -> bool:
    """Ollaya/决策影子旁路：默认关；``AIPLAT_ANSWER_AUDIT_SHADOW=1`` 才投递。

    不改变主路径三态；失败静默。真 HTTP 还须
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
) -> str:
    """构造给 Ollaya 的短 state（特征优先；默认无长原文）。

    Args:
        verdict: 硬规则三态。
        answer: 答文。
        refetch_blob: 重查摘要拼接。
    """
    check_bits = []
    for c in (verdict.checks or [])[:8]:
        check_bits.append(f"{c.id}={'ok' if c.ok else 'fail'}")
    lines = [
        "task: judge answer trustworthiness vs refetch evidence only",
        f"rule_status={verdict.status}",
        f"answer_len={len(answer or '')}",
        f"refetch_len={len(refetch_blob or '')}",
        "checks=" + (";".join(check_bits) if check_bits else "none"),
    ]
    if _audit_shadow_include_text():
        lines.append("answer_clip=" + _clip(answer or "", 240))
        lines.append("refetch_clip=" + _clip(refetch_blob or "", 400))
    return "\n".join(lines)


def _clip(text: str, n: int) -> str:
    t = (text or "").strip()
    if len(t) <= n:
        return t
    return t[:n].rstrip() + "…"


def _hash_excerpt(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def _dom_excerpt(page_data: str) -> str:
    """从 pageData 抽 DOM/按钮短摘（不整页 dump）。"""
    try:
        from core.apps.digital_human.service.analyze_page import (
            _page_map_from_visible_text,
            _parse_page_map_blob,
        )
    except Exception:
        return ""
    m = _parse_page_map_blob(page_data) or _page_map_from_visible_text(page_data)
    if not isinstance(m, dict):
        # 可读摘回退
        raw = page_data or ""
        bits: List[str] = []
        for label in ("顶栏按钮:", "按钮:", "页签:"):
            idx = raw.find(label)
            if idx >= 0:
                bits.append(_clip(raw[idx : idx + 180], 180))
        return "；".join(bits)
    labels: List[str] = []
    for key in ("buttons", "tabs", "actions"):
        rows = m.get(key)
        if not isinstance(rows, list):
            continue
        for row in rows[:24]:
            if isinstance(row, dict):
                lab = str(row.get("label") or row.get("text") or row.get("name") or "").strip()
            else:
                lab = str(row or "").strip()
            if lab and lab not in labels:
                labels.append(lab)
    title = str(m.get("title") or m.get("heading") or "").strip()
    parts = []
    if title:
        parts.append(f"标题:{title}")
    if labels:
        parts.append("控件:" + "、".join(labels[:20]))
    return "；".join(parts)


def refetch_source(
    source_id: str,
    *,
    question: str = "",
    page_data: str = "",
    brief: str = "",
    constitution: str = "",
) -> Dict[str, Any]:
    """按闭集源 id 独立重查短摘。

    Args:
        source_id: 目录内源 id。
        question: 用户问句（知识摘录用）。
        page_data: 本轮 pageData 文本。
        brief: 平台简报文本。
        constitution: 心智卡文本。

    Returns:
        ok / excerpt / skipped / note。
    """
    from core.apps.digital_human.service.lookup_plan import catalog_ids, catalog_by_id

    sid = (source_id or "").strip()
    if not sid or sid not in catalog_ids():
        return {"ok": False, "excerpt": "", "skipped": False, "note": "illegal_source"}
    if sid in _UNWIRED:
        return {
            "ok": False,
            "excerpt": "",
            "skipped": True,
            "note": "skipped_unwired",
        }

    excerpt = ""
    note = ""
    try:
        if sid == "page_data":
            excerpt = _clip(page_data or "", _EXCERPT_MAX)
        elif sid == "page_dom":
            excerpt = _clip(_dom_excerpt(page_data or ""), _EXCERPT_MAX)
        elif sid == "brief":
            excerpt = _clip(brief or "", _EXCERPT_MAX)
        elif sid == "constitution":
            if constitution:
                excerpt = _clip(constitution, _EXCERPT_MAX)
            else:
                from core.apps.digital_human.service.consultant_knowledge import (
                    load_constitution_card,
                )

                excerpt = _clip(load_constitution_card() or "", _EXCERPT_MAX)
        elif sid in (
            "domain_yaml",
            "capabilities",
            "wiki_controlled",
            "code_graph",
            "capability_graph",
        ):
            from core.apps.digital_human.service.query_platform_knowledge import (
                query_platform_knowledge,
            )

            force = sid in ("domain_yaml", "code_graph", "capability_graph")
            pack = query_platform_knowledge(
                question or "平台怎么用",
                page_data=page_data or "",
                force=force,
                include_system_truth=sid in ("code_graph", "capability_graph") or None,
            )
            excerpt = _clip(str(pack.get("excerpt") or ""), _EXCERPT_MAX)
            if not excerpt and pack.get("notes"):
                note = ";".join(str(x) for x in (pack.get("notes") or [])[:3])
        else:
            note = "unhandled_source"
    except Exception as e:
        logger.debug("refetch_source %s failed: %s", sid, e, exc_info=True)
        return {"ok": False, "excerpt": "", "skipped": False, "note": str(e)[:120]}

    src = catalog_by_id().get(sid)
    return {
        "ok": bool(excerpt.strip()),
        "excerpt": excerpt,
        "skipped": False,
        "note": note,
        "skill": (src.skill if src else "") or "",
    }


def build_cited_evidence(
    sources: Sequence[str],
    *,
    question: str = "",
    page_data: str = "",
    brief: str = "",
    constitution: str = "",
) -> List[Citation]:
    """按选源计划构建依据包（citation 正文只来自 refetch）。

    Args:
        sources: LookupPlan.sources。
        question: 用户问句。
        page_data: pageData。
        brief: 简报。
        constitution: 心智卡。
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
            )
        )
    return out


def append_citation_footer(answer: str, citations: Sequence[Citation]) -> str:
    """答文末追加一行依据源 id（不贴长摘）。

    Args:
        answer: 答文。
        citations: 依据列表。
    """
    ans = (answer or "").rstrip()
    ids = [c.source_id for c in citations if c.source_id]
    if not ids:
        return ans
    # 避免重复追加
    if "依据：" in ans[-80:]:
        return ans
    line = "依据：" + "、".join(ids[:4])
    return f"{ans}\n{line}" if ans else line


_IDENT_RE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
# 答中「必填/必须/需要」后紧跟的疑似字段名（英文标识或短中文）
_REQUIRED_CLAIM_RE = re.compile(
    r"(?:必填|必须|需要|还要|还应|以及)[：:\s]*([a-z][a-z0-9_]{2,40}|[\u4e00-\u9fff]{2,12})"
)


def _token_overlap(answer: str, evidence: str) -> int:
    from core.apps.digital_human.service.answer_chain import (
        extract_field_tokens_from_evidence,
    )

    tokens = extract_field_tokens_from_evidence(evidence)
    if not tokens:
        # 中文短标签：证据里的 2+ 字片断若出现在答中
        labels = re.findall(r"[\u4e00-\u9fff]{2,12}", evidence or "")
        seen = set()
        hits = 0
        for lab in labels[:40]:
            if lab in seen:
                continue
            seen.add(lab)
            if lab in (answer or ""):
                hits += 1
        return hits
    return sum(1 for t in tokens if t in (answer or ""))


def _invented_idents(answer: str, evidence: str) -> List[str]:
    """答中出现、重查摘要中没有的 snake_case 标识（疑似捏造字段）。

    Args:
        answer: 答文。
        evidence: 重查拼接摘要。
    """
    ev = evidence or ""
    out: List[str] = []
    seen = set()
    for tok in _IDENT_RE.findall(answer or ""):
        if tok in seen:
            continue
        seen.add(tok)
        if tok not in ev:
            out.append(tok)
        if len(out) >= 12:
            break
    return out


def _unsupported_required_claims(answer: str, evidence: str) -> List[str]:
    """「必填/必须…」声称但不在重查摘要中的项。

    Args:
        answer: 答文。
        evidence: 重查摘要。
    """
    ev = evidence or ""
    bad: List[str] = []
    for m in _REQUIRED_CLAIM_RE.finditer(answer or ""):
        claim = (m.group(1) or "").strip()
        if not claim:
            continue
        if claim in ev:
            continue
        # 纯语气词跳过
        if claim in ("上传", "提供", "填写", "确认", "查看", "打开"):
            continue
        bad.append(claim)
        if len(bad) >= 8:
            break
    return bad


def _rule_overreach(answer: str, evidence: str) -> AuditCheck:
    """P0 过满硬规则：捏造标识 / 无据必填声称 / 答过长且贴合弱。

    Args:
        answer: 答文。
        evidence: 重查摘要。
    """
    ans = (answer or "").strip()
    ev = (evidence or "").strip()
    invented = _invented_idents(ans, ev)
    claims = _unsupported_required_claims(ans, ev)
    overlap = _token_overlap(ans, ev)
    long_thin = len(ans) > 160 and overlap <= 1 and len(ev) < max(40, len(ans) // 4)

    details = []
    if invented:
        details.append("invented=" + ",".join(invented[:5]))
    if claims:
        details.append("claims=" + ",".join(claims[:5]))
    if long_thin:
        details.append(f"long_thin len={len(ans)} overlap={overlap}")

    # ≥2 个无据标识，或 ≥1 无据必填声称，或明显长而虚 → 过满
    over = len(invented) >= 2 or len(claims) >= 1 or long_thin
    return AuditCheck(
        "rule_overreach",
        ok=not over,
        detail=";".join(details) if details else "ok",
    )


def _maybe_enqueue_audit_shadow(
    *,
    question: str,
    answer: str,
    verdict: AuditVerdict,
    refetch_blob: str,
) -> None:
    """P1：异步影子投递（默关）；不 await、不改 verdict。

    Args:
        question: 问句。
        answer: 答文。
        verdict: 当前硬规则结果。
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
            # 默认不存原文；仅特征长度 + 结构化 state，避免泄漏
            "answer_len": len(answer or ""),
            "refetch_len": len(refetch_blob or ""),
            "checks": [c.to_dict() for c in verdict.checks[:8]],
            "decision_state": build_audit_decision_state(
                verdict=verdict,
                answer=answer,
                refetch_blob=refetch_blob,
            ),
        }
        get_shadow_dispatcher().try_enqueue(payload)
    except Exception:
        logger.debug("answer_audit shadow enqueue skipped", exc_info=True)


def _rule_verdict(
    answer: str,
    citations: Sequence[Citation],
    refetch_rows: List[Dict[str, Any]],
) -> AuditVerdict:
    """确定性规则优先判定（含 P0 过满）。"""
    checks: List[AuditCheck] = []
    refetch_excerpts = [
        {"source_id": str(r.get("source_id") or ""), "excerpt": _clip(str(r.get("excerpt") or ""), _REFETCH_MAX)}
        for r in refetch_rows
        if r.get("source_id")
    ]

    if not citations:
        return AuditVerdict(
            status="untrusted",
            reason="无可背书的闭集依据声明",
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

    non_empty = [r for r in refetch_rows if str(r.get("excerpt") or "").strip()]
    ratio = (len(non_empty) / max(1, len(refetch_rows))) if refetch_rows else 0.0
    checks.append(
        AuditCheck(
            "refetch_nonempty",
            ok=ratio >= 0.5,
            detail=f"nonempty_ratio={ratio:.2f}",
        )
    )

    blob = "\n".join(str(r.get("excerpt") or "") for r in non_empty)
    overlap = _token_overlap(answer, blob)
    grounded = overlap >= 1 or (
        len((answer or "").strip()) < 40 and ratio >= 0.5 and "未见" in (answer or "")
    )
    # 答声称未见但 DOM 重查有控件名撞车 → 冲突
    conflict = False
    if any(x in (answer or "") for x in ("未见", "没有按钮", "找不到")):
        dom = next((r for r in non_empty if r.get("source_id") == "page_dom"), None)
        if dom and str(dom.get("excerpt") or "").strip():
            # 弱冲突：有 DOM 摘且答全盘否定
            if "控件:" in str(dom.get("excerpt")) and "未见" in (answer or ""):
                conflict = True
    checks.append(
        AuditCheck(
            "answer_grounded",
            ok=grounded and not conflict,
            detail=f"overlap={overlap};conflict={conflict}",
        )
    )

    over = _rule_overreach(answer, blob)
    checks.append(over)

    if conflict or ratio < 0.25:
        status: AuditStatus = "untrusted"
        reason = "重查依据不足或与本页实况冲突，不可背书"
    elif not over.ok and len(_invented_idents(answer, blob)) >= 2:
        status = "untrusted"
        reason = "答中出现重查未见的字段标识，不可背书"
    elif not over.ok:
        status = "partial"
        reason = "答文可能超出重查依据（硬规则过满）"
    elif grounded and ratio >= 0.5:
        status = "trusted"
        reason = "重查闭集源命中，答文与依据一致"
    else:
        status = "partial"
        reason = "有部分重查依据，但贴合偏弱"

    return AuditVerdict(
        status=status,
        reason=reason,
        checks=checks,
        refetch_excerpts=refetch_excerpts,
    )


async def _llm_soft_overreach(
    answer: str,
    refetch_blob: str,
    *,
    llm_generate: Any = None,
) -> Optional[AuditStatus]:
    """规则不足以判过满时的短 LLM；只返回三态或 None。"""
    if not (answer or "").strip() or not (refetch_blob or "").strip():
        return None
    prompt = (
        "你是依据审计员。只根据「重查摘要」判断答文是否超出依据。"
        "只输出 JSON：{\"status\":\"trusted|partial|untrusted\",\"reason\":\"一句\"}\n"
        "禁止使用通识当真相；重查摘要未见的具体字段/按钮名若答中当作事实 → untrusted 或 partial。\n\n"
        f"重查摘要:\n{_clip(refetch_blob, 1200)}\n\n"
        f"答文:\n{_clip(answer, 800)}\n"
    )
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
            return st
    except Exception:
        logger.debug("audit llm soft check failed", exc_info=True)
    return None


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
) -> AuditVerdict:
    """独立重查后出具三态审计。

    Args:
        question: 用户问句。
        answer: 小朱最终答文。
        citations: 依据声明（source_id 列表权威；excerpt 不信任为真值）。
        page_data: pageData。
        brief: 简报。
        constitution: 心智卡。
        llm_generate: 测试可注入。
        skip_llm: 强制跳过 LLM 软判。
    """
    from core.apps.digital_human.service.lookup_plan import catalog_ids

    try:
        # 非法 source_id → untrusted
        bad = [
            c.source_id
            for c in citations
            if c.source_id and c.source_id not in catalog_ids()
        ]
        if bad:
            return AuditVerdict(
                status="untrusted",
                reason="依据含闭集外源，不可背书",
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

        verdict = _rule_verdict(answer, citations, refetch_rows)
        blob = "\n".join(
            str(r.get("excerpt") or "")
            for r in refetch_rows
            if str(r.get("excerpt") or "").strip()
        )
        _maybe_enqueue_audit_shadow(
            question=question,
            answer=answer,
            verdict=verdict,
            refetch_blob=blob,
        )

        # P2：生成式软审默认关；仅显式开启且硬规则仍 trusted、答较长时补一刀
        need_llm = (
            not skip_llm
            and llm_soft_audit_enabled()
            and verdict.status == "trusted"
            and len((answer or "").strip()) > 120
        )
        if need_llm:
            soft = await _llm_soft_overreach(
                answer, blob, llm_generate=llm_generate
            )
            if soft == "partial" or soft == "untrusted":
                verdict.status = soft
                verdict.reason = "重查后认为答文可能超出依据（软审）"
                verdict.checks.append(
                    AuditCheck("llm_overreach", False, soft)
                )
            elif soft == "trusted":
                verdict.checks.append(AuditCheck("llm_overreach", True, "ok"))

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
