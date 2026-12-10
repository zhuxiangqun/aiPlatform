"""Step4 归一化：抽样降级、交付计划合并、分数/就绪度校准。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Set

_CHECKLIST_IDS = (
    "scope",
    "actors",
    "out_of_scope",
    "functional",
    "nfr",
    "data",
    "compliance",
    "acceptance",
    "open_questions",
)
_READINESS = ("ready", "needs_work", "insufficient")
_SEVERITY = ("high", "medium", "low")
_STATUS = ("present", "weak", "missing")
_DOC_KINDS = ("formal_srs", "brief", "notes", "mixed", "unclear")

_LABELS = {
    "scope": "范围与目标",
    "actors": "角色/客户类型",
    "out_of_scope": "范围外/不做",
    "functional": "功能主路径",
    "nfr": "非功能约束",
    "data": "数据与资产",
    "compliance": "合规与数据主权",
    "acceptance": "验收/成功标准",
    "open_questions": "开放问题",
}

_PLAN_COOCCUR = ("交付计划", "里程碑", "责任方", "放行安排", "决策截止", "计划绑定")
_COMPLIANCE_EXCLUDE = ("律师判定", "白标实体", "等保", "数据主权", "合规实体", "GDPR")


def _is_sample_unseen_blob(blob: str) -> bool:
    """是否抽样未见类表述。

    Args:
        blob: 拼串。
    """
    return "抽样未见" in blob or "抽样中未见" in blob


def _is_delivery_plan_family(blob: str) -> bool:
    """是否「计划绑定」性质缺口（非合规实体缺失）。

    Args:
        blob: 标题+详情+建议。
    """
    if any(x in blob for x in _COMPLIANCE_EXCLUDE) and not any(
        x in blob for x in ("交付计划", "里程碑", "责任方未写")
    ):
        return False
    return any(x in blob for x in _PLAN_COOCCUR)


def _merge_delivery_plan_gaps(gaps: List[Dict[str, Any]]) -> tuple[List[Dict[str, Any]], List[dict]]:
    """合并交付计划族缺口为一条，detail 分号列子项。

    Args:
        gaps: 已规范化 gaps。
    """
    family = [g for g in gaps if _is_delivery_plan_family(f"{g['title']}\n{g['detail']}\n{g['suggestion']}")]
    others = [g for g in gaps if g not in family]
    merged_meta: List[dict] = []
    if len(family) <= 1:
        return gaps, merged_meta
    # 取最高 severity（样本限已是 low）
    order = {"high": 0, "medium": 1, "low": 2}
    family_sorted = sorted(family, key=lambda g: order.get(g["severity"], 9))
    head = dict(family_sorted[0])
    sub = [g["title"] for g in family]
    head["id"] = head.get("id") or "delivery-plan-family"
    head["title"] = "缺交付计划与里程碑安排"[:160]
    head["detail"] = "; ".join(sub)[:600]
    if "对照" not in head.get("suggestion", ""):
        head["suggestion"] = "将门禁绑定到里程碑×责任方×未满足处置，写入交付计划附录"[:400]
    merged_meta.append(
        {
            "into_id": head["id"],
            "from_ids": [g["id"] for g in family],
            "reason": "delivery_plan_family",
        }
    )
    return [head] + others, merged_meta


def normalize_requirement_review(
    raw: Any,
    *,
    toc_confidence: float = 0.0,
    toc_proves: Optional[Sequence[str]] = None,
    has_delivery_plan_signal: bool = False,
) -> Dict[str, Any]:
    """规范化审阅结果（对齐 rubric 1.0.1）。

    Args:
        raw: LLM JSON。
        toc_confidence: 结构地图置信度 0..1。
        toc_proves: 已证明章节 id 列表。
        has_delivery_plan_signal: 正文/窗内已有交付计划信号。

    Returns:
        稳定结构的审阅 dict。
    """
    data = raw if isinstance(raw, dict) else {}
    proves: Set[str] = set(toc_proves or [])
    readiness = str(data.get("readiness") or "needs_work").strip().lower()
    if readiness not in _READINESS:
        readiness = "needs_work"
    doc_kind = str(data.get("doc_kind") or "unclear").strip().lower()
    if doc_kind not in _DOC_KINDS:
        doc_kind = "unclear"
    try:
        score = int(data.get("score") or 0)
    except Exception:
        score = 0
    score = max(0, min(100, score))

    strengths: List[str] = []
    for s in data.get("strengths") or []:
        t = str(s or "").strip()
        if len(t) >= 4:
            strengths.append(t[:200])
        if len(strengths) >= 5:
            break

    gaps: List[Dict[str, Any]] = []
    for i, g in enumerate(data.get("gaps") or []):
        if not isinstance(g, dict):
            continue
        title = str(g.get("title") or "").strip()
        if len(title) < 4:
            continue
        sev = str(g.get("severity") or "medium").strip().lower()
        if sev not in _SEVERITY:
            sev = "medium"
        detail = str(g.get("detail") or "").strip()[:600]
        suggestion = str(g.get("suggestion") or "").strip()[:400]
        evidence = str(g.get("evidence") or "").strip()[:240]
        blob = f"{title}\n{detail}\n{suggestion}"
        sample_limited = _is_sample_unseen_blob(blob) or bool(g.get("sample_limited"))
        if sample_limited:
            if sev in ("high", "medium"):
                sev = "low"
            if "补齐" in suggestion and "对照" not in suggestion:
                suggestion = "人工对照全文核实（抽样未见不等于缺失）；建议用「重点章重评」"[:400]
            if not evidence:
                evidence = "抽样未见"
        # 已见交付计划信号则丢掉催补交付计划的实质缺口
        if has_delivery_plan_signal and _is_delivery_plan_family(blob) and not sample_limited:
            continue
        gaps.append(
            {
                "id": str(g.get("id") or f"gap-{i + 1}").strip()[:64],
                "severity": sev,
                "title": title[:160],
                "detail": detail,
                "suggestion": suggestion,
                "sample_limited": sample_limited,
                "evidence": evidence,
            }
        )
        if len(gaps) >= 10:
            break

    gaps, merge_meta = _merge_delivery_plan_gaps(gaps)

    checklist: List[Dict[str, Any]] = []
    raw_cl = data.get("checklist") if isinstance(data.get("checklist"), list) else []
    by_id = {
        str(x.get("id") or "").strip(): x
        for x in raw_cl
        if isinstance(x, dict) and str(x.get("id") or "").strip()
    }
    for cid in _CHECKLIST_IDS:
        item = by_id.get(cid)
        if item is None:
            checklist.append(
                {
                    "id": cid,
                    "label": _LABELS.get(cid, cid)[:40],
                    "status": "weak",
                    "note": "本轮未单独评",
                    "sample_limited": False,
                    "evidence": "",
                }
            )
            continue
        st = str(item.get("status") or "missing").strip().lower()
        if st not in _STATUS:
            st = "missing"
        note = str(item.get("note") or "").strip()[:240]
        evidence = str(item.get("evidence") or "").strip()[:240]
        sample_limited = bool(item.get("sample_limited")) or (
            st == "weak" and ("抽样" in note or "未见" in note)
        )
        # R0：抽样未见保持 weak + sample_limited（诚实展示）
        if sample_limited:
            st = "weak"
            if "对照" not in note and "抽样" not in note:
                note = (note + "；抽样未见≠缺失").strip("；")[:240]
            if not evidence:
                evidence = "抽样未见"
        if st == "present" and not evidence:
            evidence = note[:240] or "未标注"
        if st == "missing" and sample_limited:
            st = "weak"
        checklist.append(
            {
                "id": cid,
                "label": str(item.get("label") or _LABELS.get(cid) or cid)[:40],
                "status": st,
                "note": note,
                "sample_limited": sample_limited,
                "evidence": evidence,
            }
        )

    substantive = [g for g in gaps if not g.get("sample_limited")]
    has_blocking = any(g["severity"] in ("high", "medium") for g in substantive)
    # 真 missing：非 sample_limited 的 missing
    missing_n = sum(
        1 for c in checklist if c["status"] == "missing" and not c.get("sample_limited")
    )
    only_sample_gaps = (not has_blocking) and (
        not substantive or all(g.get("sample_limited") for g in gaps)
    )

    toc_ok = toc_confidence >= 0.7 and {"scope", "functional", "acceptance"}.issubset(proves)
    if (
        doc_kind == "formal_srs"
        and only_sample_gaps
        and missing_n == 0
        and readiness in ("needs_work", "ready")
    ):
        if toc_ok:
            readiness = "ready"
            score = max(score, 72)
            if not any("抽样" in s for s in strengths):
                strengths = (["结构已证关键章存在；抽样未见不等于缺失"] + strengths)[:5]
        elif readiness == "needs_work" or only_sample_gaps:
            readiness = "needs_work"
            score = min(score, 84)
            if score < 50 and doc_kind == "formal_srs":
                score = max(score, 50)

    # readiness 与分数带一致性：ready 不应 <70；needs_work 不应 ≥85（校准后）
    if readiness == "ready" and score < 70:
        score = 70
    if readiness == "needs_work" and score >= 85:
        score = 84
    if readiness == "insufficient" and score >= 40:
        score = min(score, 39)

    block_without_ack = readiness == "insufficient"
    return {
        "summary": str(data.get("summary") or "").strip()[:400],
        "doc_kind": doc_kind,
        "readiness": readiness,
        "score": score,
        "strengths": strengths,
        "gaps": gaps,
        "checklist": checklist,
        "block_without_ack": block_without_ack,
        "can_generate_after_ack": True,
        "_gaps_merged": merge_meta,
    }
