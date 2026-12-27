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
_CLASS_LABEL_CAP = 12
_CARDS_CAP = 20
# 为什么：卡片+抽样过大时模型易截断输出 → parse_error「LLM 未返回 JSON」
_BOOTSTRAP_EXCERPT_MAX = 12_000
_BOOTSTRAP_MAX_TOKENS = 2500

# 平台/系统占位域：默认不作为规格选域绑定目标（SSOT → DomainRouter）
def _load_placeholder_domains() -> frozenset:
    """从 DomainRouter 派生占位域；导入失败时仅保留 default。"""
    try:
        from core.harness.knowledge.domain_router import DomainRouter

        return DomainRouter.platform_placeholder_domains()
    except Exception:
        logging.getLogger("srs_delivery_review.bootstrap").debug(
            "DomainRouter placeholder domains unavailable", exc_info=True
        )
        return frozenset({"default"})


PLATFORM_PLACEHOLDER_DOMAINS = _load_placeholder_domains()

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
        "compliance_preset_options": load_compliance_presets(),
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
                "description": str((meta or {}).get("description") or "")[:200],
                "class_labels": labels[:_CLASS_LABEL_CAP],
                "class_count": int((meta or {}).get("class_count") or len(labels) or 0),
            }
        )
    return cards


def load_compliance_presets() -> List[str]:
    """加载评估页合规勾选预设（SSOT：同目录 compliance_presets.json）。

    Returns:
        预设字面量列表；文件缺失时返回空列表。
    """
    path = Path(__file__).resolve().parent / "compliance_presets.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        raw = data.get("presets") if isinstance(data, dict) else None
        if not isinstance(raw, list):
            return []
        out: List[str] = []
        for x in raw:
            s = str(x or "").strip()
            if s and s not in out:
                out.append(s)
        return out
    except Exception:
        logger.warning("load_compliance_presets failed", exc_info=True)
        return []


def load_compliance_canonical_hints() -> List[str]:
    """加载合规近义→预设字面量的提示句（给人/模型读，非代码别名表）。

    Returns:
        提示句列表。
    """
    path = Path(__file__).resolve().parent / "compliance_presets.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        raw = data.get("canonical_hints") if isinstance(data, dict) else None
        if not isinstance(raw, list):
            return []
        return [str(x).strip() for x in raw if str(x or "").strip()]
    except Exception:
        return []


def _load_bootstrap_prompt() -> str:
    """加载 FDE bootstrap prompt（与 judge_prompt 同目录）。"""
    return (Path(__file__).resolve().parent / "bootstrap_prompt.md").read_text(encoding="utf-8")


async def _llm_bootstrap_json(*, prompt: str) -> tuple[Optional[Dict[str, Any]], Optional[str]]:
    """调用 LLM 并解析 JSON；失败时做一次修复重试（对齐审阅 handler）。

    Args:
        prompt: 完整 user prompt。

    Returns:
        (parsed_dict_or_none, error_or_none)。
    """
    from core.api.core_facade import best_model_for_purpose, sys_llm_generate

    # 与同 Skill 审阅路径一致优先 skill_execution，再 reasoning/clarify
    model_name = (
        best_model_for_purpose("skill_execution")
        or best_model_for_purpose("reasoning")
        or best_model_for_purpose("clarify")
    )
    if not model_name:
        return None, "无可用 skill_execution/reasoning 模型"

    async def _once(messages: list, temperature: float) -> str:
        # 为什么：FDE bootstrap 一次性 JSON，禁会话组装（minimal-ok: srs bootstrap）
        result = await sys_llm_generate(
            None,
            messages,
            model_name=model_name,
            max_tokens=_BOOTSTRAP_MAX_TOKENS,
            temperature=temperature,
            purpose="skill_execution",
            gate_mode="minimal",  # minimal-ok: envelope
            trace_context={
                "source": "srs_delivery_review.fde_bootstrap",
                "purpose": "skill_execution",
                "skip_claude_md": True,
            },
        )
        return (
            result.get("content", "")
            if isinstance(result, dict)
            else str(getattr(result, "content", "") or result)
        )

    content = await _once([{"role": "user", "content": prompt}], 0.15)
    parsed = _parse_llm_json(content)
    if parsed:
        return parsed, None

    # 为什么：长 JSON 常被截断或夹杂说明文字；与审阅相同做一次修复重试
    repair_src = (content or "")[:8000]
    if not repair_src.strip():
        logger.warning("bootstrap LLM empty content")
        return None, "LLM 未返回 JSON"
    content2 = await _once(
        [
            {
                "role": "user",
                "content": (
                    "将下列内容修复为单个合法 JSON 对象（不要围栏、不要注释），"
                    "须含 assess_fields 与 domain_recommendation：\n"
                    + repair_src
                ),
            }
        ],
        0.0,
    )
    parsed2 = _parse_llm_json(content2)
    if parsed2:
        return parsed2, None
    logger.warning(
        "bootstrap LLM JSON parse failed; len=%s head=%r",
        len(content or ""),
        (content or "")[:180],
    )
    return None, "LLM 未返回 JSON"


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
        "compliance_preset_options": load_compliance_presets(),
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
    if len(excerpt) > _BOOTSTRAP_EXCERPT_MAX:
        excerpt = excerpt[:_BOOTSTRAP_EXCERPT_MAX] + "\n…(bootstrap 抽样截断)"
    toc_summary = (
        f"confidence={toc['toc_confidence']}; basis={toc['toc_basis']}; "
        f"proves={toc['proves']}; delivery_plan_signal={toc['has_delivery_plan_signal']}"
    )

    cards = build_ontology_domain_cards(include_platform=include_platform_domains)
    cards_sorted = sorted(cards, key=lambda c: int(c.get("class_count") or 0), reverse=True)
    cards_for_llm = cards_sorted[:_CARDS_CAP]
    # 送入模型的卡片再压一档体积（去掉 class_count）
    cards_compact = [
        {
            "id": c.get("id"),
            "name": c.get("name"),
            "description": c.get("description"),
            "class_labels": c.get("class_labels") or [],
        }
        for c in cards_for_llm
    ]
    known_ids = {str(c.get("id") or "") for c in cards_for_llm}

    try:
        presets = load_compliance_presets()
        preset_csv = "、".join(presets) if presets else "（配置未加载）"
        hints = load_compliance_canonical_hints()
        hints_block = "；".join(hints) if hints else ""
        prompt = (
            _load_bootstrap_prompt()
            .replace("${customer_namespace}", ns or "(未指定)")
            .replace("${title}", title_s)
            .replace("${toc_summary}", toc_summary)
            .replace("${requirement_excerpt}", excerpt)
            .replace(
                "${domain_cards_json}",
                json.dumps(cards_compact, ensure_ascii=False),
            )
            .replace("${compliance_preset_list}", preset_csv)
            .replace("${compliance_canonical_hints}", hints_block)
        )
        parsed, err = await _llm_bootstrap_json(prompt=prompt)
        if not parsed:
            out = empty_bootstrap_payload(
                error=err or "LLM 未返回 JSON",
                method="parse_error" if (err or "").startswith("LLM") else "fallback",
            )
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
