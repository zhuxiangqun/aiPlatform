"""答链权威源查找计划：已接线 Provider 闭集 + LLM 结构化选源。

非目标：不读人手 when_to_use YAML；不用问句线索词表做主路由；不开放 CRAG；不让模型自造源 id。
入口：``select_lookup_plan`` / ``format_lookup_hint`` / ``load_source_catalog``。
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

_DEFAULT_SOURCES: Tuple[str, ...] = ("page_data", "brief")
_MAX_SOURCES = 4
_PAGE_SUMMARY_CHARS = 400


@dataclass(frozen=True)
class LookupSource:
    """闭集权威源一条（由 EvidenceProvider 投影，兼容旧调用方）。

    Attributes:
        id: 源 id。
        title: 短标题。
        auto_hint: 机器短说明（原 when_to_use 槽位，无人写散文）。
        skill: 对应 Skill 名；空表示仅用已注入上下文。
        when_to_use: 兼容旧字段名，值同 auto_hint。
        do_not_use_for: 已废弃，恒为空。
    """

    id: str
    title: str
    auto_hint: str = ""
    skill: str = ""
    when_to_use: str = ""
    do_not_use_for: str = ""


@dataclass
class LookupPlan:
    """本轮有序取证计划。

    Attributes:
        sources: 已校验的有序源 id。
        reason: 选源理由（可空）。
        required_skills: 由注册表 skill 字段推导的去重 Skill。
        fallback: 是否走了保守默认。
        raw_model: 模型原始输出摘要（可观测，截断）。
    """

    sources: List[str] = field(default_factory=list)
    reason: str = ""
    required_skills: List[str] = field(default_factory=list)
    fallback: bool = False
    raw_model: str = ""


def _provider_to_lookup(p: Any) -> LookupSource:
    hint = str(getattr(p, "auto_hint", "") or getattr(p, "title", "") or "")
    return LookupSource(
        id=str(p.id),
        title=str(p.title or p.id),
        auto_hint=hint,
        skill=str(getattr(p, "skill", "") or ""),
        when_to_use=hint,
        do_not_use_for="",
    )


def load_source_catalog(*, reload: bool = False) -> List[LookupSource]:
    """加载闭集权威源（代码注册表投影）。

    Args:
        reload: 兼容旧 API；注册表为常量。
    """
    from core.apps.digital_human.service.evidence_providers import list_providers

    return [_provider_to_lookup(p) for p in list_providers(reload=reload)]


def catalog_ids() -> frozenset:
    """闭集 id 集合。"""
    from core.apps.digital_human.service.evidence_providers import provider_ids

    return provider_ids()


def catalog_by_id() -> Dict[str, LookupSource]:
    """id → LookupSource。"""
    return {s.id: s for s in load_source_catalog()}


def catalog_prompt_block(*, max_chars: int = 2200) -> str:
    """把注册表打成给选源 LLM 的短清单（无人写何时用散文）。

    Args:
        max_chars: 截断上限。
    """
    from core.apps.digital_human.service.evidence_providers import catalog_prompt_lines

    return catalog_prompt_lines(max_chars=max_chars)


def summarize_page_for_lookup(page_data: str = "") -> str:
    """极短页上下文：键名/短值，不含 howto 长文。

    Args:
        page_data: 本轮 pageData 文本或 JSON 串。
    """
    text = (page_data or "").strip()
    if not text:
        return "（无 pageData）"
    keys = re.findall(
        r"(?:^|[；;\n])\s*([A-Za-z_\u4e00-\u9fff][\w\u4e00-\u9fff]{0,40})\s*[：:]",
        text,
    )
    keys = [k for k in keys if not re.search(r"HowTo|Howto|PreferredPath|答法", k, re.I)]
    uniq: List[str] = []
    seen = set()
    for k in keys:
        if k in seen:
            continue
        seen.add(k)
        uniq.append(k)
        if len(uniq) >= 24:
            break
    head = "键: " + ("、".join(uniq) if uniq else "（未解析到键）")
    snippet = re.sub(r"\s+", " ", text)[:220]
    out = f"{head}\n摘要: {snippet}"
    if len(out) > _PAGE_SUMMARY_CHARS:
        return out[:_PAGE_SUMMARY_CHARS].rstrip() + "…"
    return out


def validate_sources(ids: Sequence[str]) -> List[str]:
    """过滤非法 id、去重保序、截断。

    Args:
        ids: 模型或调用方给出的源 id 列表。
    """
    allowed = catalog_ids()
    out: List[str] = []
    seen = set()
    for raw in ids:
        sid = str(raw or "").strip()
        if not sid or sid not in allowed or sid in seen:
            continue
        seen.add(sid)
        out.append(sid)
        if len(out) >= _MAX_SOURCES:
            break
    return out


def skills_for_sources(sources: Sequence[str]) -> List[str]:
    """由注册表声明推导必调 Skill（去重保序）。

    Args:
        sources: 已校验源 id。
    """
    from core.apps.digital_human.service.evidence_providers import (
        skills_for_provider_ids,
    )

    return skills_for_provider_ids(sources)


def default_lookup_plan(*, reason: str = "conservative_default") -> LookupPlan:
    """保守默认计划（选源失败时）。

    Args:
        reason: 回退原因。
    """
    sources = validate_sources(list(_DEFAULT_SOURCES)) or ["page_data"]
    return LookupPlan(
        sources=sources,
        reason=reason,
        required_skills=skills_for_sources(sources),
        fallback=True,
    )


def resolve_consult_injection(
    question: str,
    page_data: str = "",
    *,
    sources: Sequence[str],
    lookup_fallback: bool = False,
) -> Dict[str, bool]:
    """由 lookup.sources 决定本轮灌证（brief/page/库存），禁止另开关键词主路径。

    Args:
        question: 用户问句。
        page_data: 本轮 pageData（仅 fallback 时给 use_page_only_brief）。
        sources: 已校验的有序源 id。
        lookup_fallback: 选源失败走默认计划时 True。

    Returns:
        inject_brief / include_inventory / inject_page / page_only_brief。
    """
    srcs = {str(s or "").strip() for s in (sources or []) if str(s or "").strip()}
    inject_brief = "brief" in srcs
    inject_page = "page_data" in srcs or "page_dom" in srcs

    from core.apps.digital_human.service.platform_status_brief import (
        asks_about_diagnosis_report,
        asks_menu_navigation,
        is_inventory_question,
        use_page_only_brief,
    )

    menu_nav = asks_menu_navigation(question)

    if not inject_brief:
        # 为什么：菜单导航题若选源漏了 brief，仍须灌全站菜单，避免本页近义控件抢答
        if menu_nav:
            return {
                "inject_brief": True,
                "include_inventory": True,
                "inject_page": inject_page,
                "page_only_brief": False,
            }
        return {
            "inject_brief": False,
            "include_inventory": False,
            "inject_page": inject_page,
            "page_only_brief": True,
        }

    if lookup_fallback:
        # 为什么：选源失败时诊断报告问法不得放开全站库存，否则会盖过本页待确认实况
        if asks_about_diagnosis_report(question) and not menu_nav:
            page_only = True
        else:
            page_only = use_page_only_brief(question, page_data)
        return {
            "inject_brief": True,
            "include_inventory": not page_only,
            "inject_page": inject_page,
            "page_only_brief": page_only,
        }

    inventory = is_inventory_question(question) or menu_nav
    return {
        "inject_brief": True,
        "include_inventory": inventory,
        "inject_page": inject_page,
        "page_only_brief": not inventory,
    }


def plan_from_source_ids(
    ids: Sequence[str],
    *,
    reason: str = "",
    fallback: bool = False,
    raw_model: str = "",
) -> LookupPlan:
    """从 id 列表构造计划（非法丢弃；空则默认）。

    Args:
        ids: 源 id。
        reason: 理由。
        fallback: 是否标记为回退。
        raw_model: 原始模型输出摘要。
    """
    sources = validate_sources(ids)
    if not sources:
        p = default_lookup_plan(reason=reason or "empty_after_validate")
        p.raw_model = (raw_model or "")[:240]
        return p
    return LookupPlan(
        sources=sources,
        reason=(reason or "")[:240],
        required_skills=skills_for_sources(sources),
        fallback=fallback,
        raw_model=(raw_model or "")[:240],
    )


def bias_plan_for_mechanism(plan: LookupPlan, question: str = "") -> LookupPlan:
    """兼容旧入口：不再做机制硬偏置（无人写「为什么→上图」改票）。

    选源只认 Provider 接线 + 选源 LLM；机制题由选源提示引导，不在此强制塞 graph。

    Args:
        plan: 选源结果。
        question: 保留参数以兼容旧调用；忽略。
    """
    _ = question
    return plan


def _extract_json_obj(text: str) -> Optional[Dict[str, Any]]:
    """从模型输出中抽出 JSON 对象。"""
    blob = (text or "").strip()
    if not blob:
        return None
    try:
        data = json.loads(blob)
        return data if isinstance(data, dict) else None
    except Exception:
        logger.debug(
            "lookup_plan json.loads failed; trying embedded object", exc_info=True
        )
    m = re.search(r"\{[\s\S]*\}", blob)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def parse_lookup_plan_response(content: str) -> LookupPlan:
    """解析选源 LLM 输出为 LookupPlan。

    Args:
        content: 模型原文。
    """
    raw = (content or "").strip()
    data = _extract_json_obj(raw)
    if not data:
        return default_lookup_plan(reason="llm_json_parse_failed")
    srcs = data.get("sources")
    if not isinstance(srcs, list):
        return default_lookup_plan(reason="llm_missing_sources")
    reason = str(data.get("reason") or "").strip()
    return plan_from_source_ids(srcs, reason=reason, raw_model=raw)


def format_lookup_hint(plan: LookupPlan) -> str:
    """把 LookupPlan 写成 Agent 取证提示。

    Args:
        plan: 选源结果。
    """
    by_id = catalog_by_id()
    lines = ["=== Agent 取证提示（已接线闭集选源）==="]
    ordered = []
    for i, sid in enumerate(plan.sources, 1):
        title = by_id[sid].title if sid in by_id else sid
        ordered.append(f"{i}.{sid}({title})")
    lines.append("本轮须按序取证: " + (" → ".join(ordered) if ordered else "（空）"))
    if plan.reason:
        lines.append(f"选源理由: {plan.reason}")
    if plan.fallback:
        lines.append("（选源回退：保守默认）")
    if plan.required_skills:
        force = []
        for sk in plan.required_skills:
            if sk == "query_platform_knowledge":
                force.append("query_platform_knowledge(force=true)")
            else:
                force.append(sk)
        lines.append("必调 Skill: " + "、".join(force))
    else:
        lines.append(
            "必调 Skill: （无；优先用已注入 page_data/简报；"
            "机制题仍应调 query_platform_knowledge）"
        )
    lines.append(
        "可用 Skill：analyze_page / query_platform_knowledge / answer_verify。"
        "机制/为何题：query_platform_knowledge 会附代码图/能力图现行短摘。"
        "作答后 answer_verify；未通过则按缺口重答。"
        "禁止自造权威源；禁止把 query_platform_knowledge 当控件目录；"
        "禁止用手册叙述代替 code_graph/capability_graph。"
    )
    return "\n".join(lines)


async def select_lookup_plan(
    question: str,
    page_data: str = "",
    *,
    llm_generate: Any = None,
    session_id: str = "",
) -> LookupPlan:
    """LLM 闭集选源；失败则保守默认。

    Args:
        question: 用户问句。
        page_data: 本轮 pageData 文本。
        llm_generate: 可注入的异步生成函数（测试 mock）；默认 facade sys_llm_generate。
        session_id: 会话 ID（走 MemoryManager/PromptAssembler 标准链）。
    """
    q = (question or "").strip()
    if not q:
        return default_lookup_plan(reason="empty_question")

    from core.harness.utils.prompt_loader import _sync_resolve

    page_summary = summarize_page_for_lookup(page_data)
    catalog = catalog_prompt_block()
    prompt = _sync_resolve(
        "dh-lookup-plan",
        catalog=catalog or "",
        question=q[:500],
        page_summary=page_summary or "(无)",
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
                max_tokens=220,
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
        plan = parse_lookup_plan_response(str(content or ""))
        return plan
    except Exception as e:
        logger.warning("select_lookup_plan failed: %s", e)
        return default_lookup_plan(reason=f"llm_error:{str(e)[:80]}")
