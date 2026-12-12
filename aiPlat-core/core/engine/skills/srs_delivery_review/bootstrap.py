"""srs_delivery_review — FDE 规格引导（选域 + 诊断字段）。

与交付前审阅共用 TOC/精读抽样；不落盘规格原文。
平台 ``POST /understand-spec-for-fde`` 经 CoreFacade 调用本模块，禁止另起平行 LLM 路径。
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.engine.skills.srs_delivery_review.excerpt import prepare_requirement_review_excerpt
from core.engine.skills.srs_delivery_review.handler import (
    _parse_llm_json,
    requirement_text_sha256,
)
from core.engine.skills.srs_delivery_review.toc import build_toc_map

logger = logging.getLogger("srs_delivery_review.bootstrap")

_SKILL_VERSION = "0.1.0-r1"
_CLASS_LABEL_CAP = 24
_CARDS_CAP = 40

# 平台/系统占位域：默认不作为规格选域绑定目标
PLATFORM_PLACEHOLDER_DOMAINS = frozenset(
    {
        "ai-knowledge",
        "default",
        "fde-delivery",
        "ai-solution",
        "aiplat-system",
        "enterprise-terms",
        "knowledge-atom",
        "bell-competition",
        "it-ops",
        "data-gov",
    }
)

_ASSESS_KEYS = (
    "company_name",
    "industry",
    "custom_industry",
    "team_size",
    "pain_points",
    "existing_tech_stack",
    "internal_data_sources",
    "external_data_sources",
    "compliance_requirements",
    "budget_range",
    "poc_timeline",
    "production_timeline",
    "current_flow",
)


def empty_bootstrap_payload(*, error: str = "", method: str = "empty") -> Dict[str, Any]:
    """规格引导失败/空输入时的结构化空壳（不落盘原文）。

    Args:
        error: 错误说明。
        method: empty|fallback|parse_error|llm|short。
    """
    return {
        "assess_fields": {k: "" for k in _ASSESS_KEYS},
        "domain_recommendation": {
            "decision": "create_new",
            "domain_id": "",
            "confidence": 0.0,
            "reason": error or "无规格正文",
            "create_meta": {"id": "", "name": "", "description": ""},
            "runner_up": None,
        },
        "method": method,
        "error": error,
        "domain_cards_count": 0,
        "text_sha256": "",
        "skill_version": _SKILL_VERSION,
        "skill": "srs_delivery_review",
        "purpose": "fde_bootstrap",
    }


def build_ontology_domain_cards(*, include_platform: bool = False) -> List[Dict[str, Any]]:
    """组装候选域本体卡片（id/name/description/类标签）。

    Args:
        include_platform: 为 True 时保留平台占位域。
    """
    from core.api.core_facade import get_ontology_domain_schema, list_ontology_domains

    cards: List[Dict[str, Any]] = []
    try:
        domains = list_ontology_domains() or []
    except Exception:
        logger.warning("list_ontology_domains failed", exc_info=True)
        return cards

    for meta in domains:
        did = str((meta or {}).get("id") or "").strip()
        if not did:
            continue
        if not include_platform and did in PLATFORM_PLACEHOLDER_DOMAINS:
            continue
        labels: List[str] = []
        try:
            schema = get_ontology_domain_schema(did)
            classes = schema.get("classes") or {}
            if isinstance(classes, dict):
                for _cid, cmeta in list(classes.items())[:_CLASS_LABEL_CAP]:
                    if isinstance(cmeta, dict):
                        lab = str(cmeta.get("label") or cmeta.get("name") or _cid).strip()
                    else:
                        lab = str(_cid).strip()
                    if lab:
                        labels.append(lab)
            elif isinstance(classes, list):
                for cmeta in classes[:_CLASS_LABEL_CAP]:
                    if isinstance(cmeta, dict):
                        lab = str(
                            cmeta.get("label") or cmeta.get("name") or cmeta.get("id") or ""
                        ).strip()
                        if lab:
                            labels.append(lab)
        except Exception:
            logger.debug("get_ontology_domain_schema failed for %s", did, exc_info=True)
        cards.append(
            {
                "id": did,
                "name": str((meta or {}).get("name") or did),
                "description": str((meta or {}).get("description") or "")[:400],
                "class_labels": labels[:_CLASS_LABEL_CAP],
                "class_count": int((meta or {}).get("class_count") or len(labels) or 0),
            }
        )
    return cards


def _load_bootstrap_prompt() -> str:
    """加载 FDE bootstrap prompt（与 judge_prompt 同目录）。"""
    return (Path(__file__).resolve().parent / "bootstrap_prompt.md").read_text(encoding="utf-8")


def _normalize_bootstrap(
    parsed: Dict[str, Any],
    *,
    known_ids: set,
    include_platform: bool,
    cards_count: int,
    sha: str,
) -> Dict[str, Any]:
    """校验并规范化 LLM 输出。

    Args:
        parsed: 模型 JSON。
        known_ids: 候选域 id 集合。
        include_platform: 是否允许占位域。
        cards_count: 卡片数。
        sha: 正文哈希。
    """
    assess = parsed.get("assess_fields") if isinstance(parsed.get("assess_fields"), dict) else {}
    rec = (
        parsed.get("domain_recommendation")
        if isinstance(parsed.get("domain_recommendation"), dict)
        else {}
    )
    decision = str(rec.get("decision") or "").strip().lower()
    if decision not in ("bind_existing", "create_new"):
        decision = "create_new"
    domain_id = str(rec.get("domain_id") or "").strip()
    reason = str(rec.get("reason") or "").strip()

    if decision == "bind_existing" and domain_id in PLATFORM_PLACEHOLDER_DOMAINS and not include_platform:
        decision = "create_new"
        domain_id = ""
        reason = (reason + "（拒绝绑定平台占位域，改为建议新建）").strip()
    if decision == "bind_existing" and domain_id and domain_id not in known_ids:
        decision = "create_new"
        domain_id = ""
        reason = (reason + "（推荐域不在候选本体列表，改为建议新建）").strip()

    try:
        confidence = float(rec.get("confidence") or 0.0)
    except (TypeError, ValueError):
        confidence = 0.0
    confidence = max(0.0, min(1.0, confidence))

    create_meta = rec.get("create_meta") if isinstance(rec.get("create_meta"), dict) else {}
    return {
        "assess_fields": {k: str(assess.get(k) or "").strip() for k in _ASSESS_KEYS},
        "domain_recommendation": {
            "decision": decision,
            "domain_id": domain_id if decision == "bind_existing" else "",
            "confidence": confidence,
            "reason": reason[:800],
            "create_meta": {
                "id": str(create_meta.get("id") or "").strip()[:64],
                "name": str(create_meta.get("name") or "").strip()[:64],
                "description": str(create_meta.get("description") or "").strip()[:400],
            },
            "runner_up": rec.get("runner_up"),
        },
        "method": "llm",
        "error": "",
        "domain_cards_count": cards_count,
        "text_sha256": sha,
        "skill_version": _SKILL_VERSION,
        "skill": "srs_delivery_review",
        "purpose": "fde_bootstrap",
    }


async def bootstrap_fde_from_requirement(
    *,
    requirement_text: str,
    customer_namespace: str = "",
    title: str = "",
    depth: str = "standard",
    include_platform_domains: bool = False,
) -> Dict[str, Any]:
    """从规格抽样抽取诊断字段 + 本体适配选域（不落盘原文）。

    与 ``review_requirement_for_delivery`` 共用 TOC / 精读窗；输出供 FDE ②③。

    Args:
        requirement_text: 完整需求正文（调用方勿二次无脑截断）。
        customer_namespace: 客户命名空间（审计/提示）。
        title: 标题或文件名。
        depth: standard|deep — 影响精读预算，与审阅一致。
        include_platform_domains: 是否允许推荐平台占位域。
    """
    text = (requirement_text or "").strip()
    ns = (customer_namespace or "").strip()
    title_s = (title or "").strip()
    depth_key = (depth or "standard").strip().lower()
    if depth_key not in ("standard", "deep"):
        depth_key = "standard"

    if not text:
        return empty_bootstrap_payload(error="无规格正文", method="empty")
    if len(text) < 20:
        out = empty_bootstrap_payload(error="规格正文过短", method="short")
        out["text_sha256"] = requirement_text_sha256(text)
        return out

    sha = requirement_text_sha256(text)
    toc = build_toc_map(text)
    excerpt, _windows = prepare_requirement_review_excerpt(text, depth=depth_key)
    toc_summary = (
        f"confidence={toc['toc_confidence']}; basis={toc['toc_basis']}; "
        f"proves={toc['proves']}; delivery_plan_signal={toc['has_delivery_plan_signal']}"
    )

    cards = build_ontology_domain_cards(include_platform=include_platform_domains)
    cards_sorted = sorted(cards, key=lambda c: int(c.get("class_count") or 0), reverse=True)
    cards_for_llm = cards_sorted[:_CARDS_CAP]
    known_ids = {str(c.get("id") or "") for c in cards_for_llm}

    try:
        from core.api.core_facade import best_model_for_purpose, sys_llm_generate

        prompt = (
            _load_bootstrap_prompt()
            .replace("${customer_namespace}", ns or "(未指定)")
            .replace("${title}", title_s)
            .replace("${toc_summary}", toc_summary)
            .replace("${requirement_excerpt}", excerpt)
            .replace(
                "${domain_cards_json}",
                json.dumps(cards_for_llm, ensure_ascii=False),
            )
        )
        model_name = best_model_for_purpose("reasoning") or best_model_for_purpose("clarify")
        if not model_name:
            out = empty_bootstrap_payload(error="无可用 reasoning 模型", method="fallback")
            out["domain_cards_count"] = len(cards_for_llm)
            out["text_sha256"] = sha
            return out

        result = await sys_llm_generate(
            None,
            [{"role": "user", "content": prompt}],
            model_name=model_name,
            max_tokens=1200,
            temperature=0.15,
            purpose="reasoning",
            trace_context={
                "source": "srs_delivery_review.fde_bootstrap",
                "purpose": "reasoning",
                "skip_claude_md": True,
            },
        )
        content = (
            result.get("content", "")
            if isinstance(result, dict)
            else str(getattr(result, "content", "") or result)
        )
        parsed = _parse_llm_json(content)
        if not parsed:
            out = empty_bootstrap_payload(error="LLM 未返回 JSON", method="parse_error")
            out["domain_cards_count"] = len(cards_for_llm)
            out["text_sha256"] = sha
            return out
        return _normalize_bootstrap(
            parsed,
            known_ids=known_ids,
            include_platform=include_platform_domains,
            cards_count=len(cards_for_llm),
            sha=sha,
        )
    except Exception as exc:
        logger.warning("bootstrap_fde_from_requirement failed: %s", str(exc)[:200])
        out = empty_bootstrap_payload(
            error=f"LLM 失败: {str(exc)[:120]}", method="fallback"
        )
        out["domain_cards_count"] = len(cards_for_llm)
        out["text_sha256"] = sha
        return out
