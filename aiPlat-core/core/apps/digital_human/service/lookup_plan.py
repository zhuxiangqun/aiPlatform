"""答链权威源查找计划：闭集目录 + LLM 结构化选源。

非目标：不用问句线索词表做主路由；不开放 CRAG；不让模型自造源 id。
入口：``select_lookup_plan`` / ``format_lookup_hint`` / ``load_source_catalog``。
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

_CATALOG_PATH = Path(__file__).with_name("lookup_source_catalog.yaml")
_DEFAULT_SOURCES: Tuple[str, ...] = ("page_data", "brief")
_MAX_SOURCES = 4
_PAGE_SUMMARY_CHARS = 400

# 已接线：code_graph / capability_graph → query_platform_knowledge（系统现行短摘）
_RESERVED_NO_SKILL = frozenset()


@dataclass(frozen=True)
class LookupSource:
    """闭集权威源一条。

    Attributes:
        id: 源 id。
        title: 短标题。
        when_to_use: 何时选用。
        skill: 对应 Skill 名；空表示仅用已注入上下文。
        do_not_use_for: 禁用场景说明。
    """

    id: str
    title: str
    when_to_use: str
    skill: str = ""
    do_not_use_for: str = ""


@dataclass
class LookupPlan:
    """本轮有序取证计划。

    Attributes:
        sources: 已校验的有序源 id。
        reason: 选源理由（可空）。
        required_skills: 由目录 skill 字段推导的去重 Skill。
        fallback: 是否走了保守默认。
        raw_model: 模型原始输出摘要（可观测，截断）。
    """

    sources: List[str] = field(default_factory=list)
    reason: str = ""
    required_skills: List[str] = field(default_factory=list)
    fallback: bool = False
    raw_model: str = ""


_catalog_cache: Optional[List[LookupSource]] = None


def load_source_catalog(*, reload: bool = False) -> List[LookupSource]:
    """加载闭集权威源目录。

    Args:
        reload: 是否强制重读磁盘。
    """
    global _catalog_cache
    if _catalog_cache is not None and not reload:
        return list(_catalog_cache)
    out: List[LookupSource] = []
    try:
        import yaml

        raw = yaml.safe_load(_CATALOG_PATH.read_text(encoding="utf-8"))
        rows = raw.get("sources") if isinstance(raw, dict) else None
        if isinstance(rows, list):
            for row in rows:
                if not isinstance(row, dict):
                    continue
                sid = str(row.get("id") or "").strip()
                if not sid:
                    continue
                out.append(
                    LookupSource(
                        id=sid,
                        title=str(row.get("title") or sid).strip(),
                        when_to_use=str(row.get("when_to_use") or "").strip(),
                        skill=str(row.get("skill") or "").strip(),
                        do_not_use_for=str(row.get("do_not_use_for") or "").strip(),
                    )
                )
    except Exception:
        logger.warning("lookup_source_catalog load failed", exc_info=True)
    if not out:
        # 最小内置，避免目录损坏时全挂
        out = [
            LookupSource("page_data", "pageData", "本页短实况"),
            LookupSource("brief", "简报", "平台库存/健康"),
        ]
    _catalog_cache = out
    return list(out)


def catalog_ids() -> frozenset:
    """闭集 id 集合。"""
    return frozenset(s.id for s in load_source_catalog())


def catalog_by_id() -> Dict[str, LookupSource]:
    """id → LookupSource。"""
    return {s.id: s for s in load_source_catalog()}


def catalog_prompt_block(*, max_chars: int = 2200) -> str:
    """把目录打成给选源 LLM 的短清单。

    Args:
        max_chars: 截断上限。
    """
    lines = ["权威源闭集（只能从下列 id 中选，禁止自造）:"]
    for s in load_source_catalog():
        skill = s.skill or "（无 Skill，用已注入上下文）"
        lines.append(
            f"- {s.id}: {s.title}；何时用: {s.when_to_use}；"
            f"Skill={skill}；勿用于: {s.do_not_use_for}"
        )
    blob = "\n".join(lines)
    if len(blob) > max_chars:
        return blob[:max_chars].rstrip() + "\n…"
    return blob


def summarize_page_for_lookup(page_data: str = "") -> str:
    """极短页上下文：键名/短值，不含 howto 长文。

    Args:
        page_data: 本轮 pageData 文本或 JSON 串。
    """
    text = (page_data or "").strip()
    if not text:
        return "（无 pageData）"
    # 键名启发式：foo: bar； 或 "foo":
    keys = re.findall(r"(?:^|[；;\n])\s*([A-Za-z_\u4e00-\u9fff][\w\u4e00-\u9fff]{0,40})\s*[：:]", text)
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
    """由目录声明推导必调 Skill（去重保序）。

    Args:
        sources: 已校验源 id。
    """
    by_id = catalog_by_id()
    out: List[str] = []
    seen = set()
    for sid in sources:
        src = by_id.get(sid)
        if not src or not src.skill:
            continue
        if sid in _RESERVED_NO_SKILL:
            continue
        if src.skill in seen:
            continue
        seen.add(src.skill)
        out.append(src.skill)
    return out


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


def bias_plan_for_mechanism(plan: LookupPlan, question: str) -> LookupPlan:
    """机制题：去掉 constitution/wiki_controlled，确保 code_graph 在前列。

    为什么：心智卡/Wiki 叙述不能冒充现行实现；与画面无关的「怎么算」须查代码图。

    Args:
        plan: LLM 或默认选源结果。
        question: 用户问句。
    """
    from core.apps.digital_human.service.query_platform_knowledge import (
        is_mechanism_question,
    )

    if not is_mechanism_question(question):
        return plan
    drop = {"constitution", "wiki_controlled"}
    kept = [s for s in (plan.sources or []) if s not in drop]
    if "code_graph" not in kept:
        kept = ["code_graph"] + kept
    else:
        # 把 code_graph 提到最前（保留其余相对序）
        kept = ["code_graph"] + [s for s in kept if s != "code_graph"]
    kept = validate_sources(kept)[:_MAX_SOURCES]
    if not kept:
        kept = ["code_graph", "page_data"]
        kept = validate_sources(kept)
    reason = (plan.reason or "").strip()
    note = "mechanism→code_graph"
    if reason and note not in reason:
        reason = f"{reason}; {note}"
    elif not reason:
        reason = note
    return LookupPlan(
        sources=kept,
        reason=reason[:240],
        required_skills=skills_for_sources(kept),
        fallback=plan.fallback,
        raw_model=plan.raw_model,
    )


def _extract_json_obj(text: str) -> Optional[Dict[str, Any]]:
    """从模型输出中抽出 JSON 对象。"""
    blob = (text or "").strip()
    if not blob:
        return None
    try:
        data = json.loads(blob)
        return data if isinstance(data, dict) else None
    except Exception:
        logger.debug("lookup_plan json.loads failed; trying embedded object", exc_info=True)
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
    lines = ["=== Agent 取证提示（LLM 闭集选源）==="]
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
        lines.append("必调 Skill: （无；优先用已注入 page_data/简报；机制题仍应调 query_platform_knowledge）")
    lines.append(
        "可用 Skill：analyze_page / query_platform_knowledge / answer_verify。"
        "机制/为何题：query_platform_knowledge 会附代码图/能力图现行短摘。"
        "作答后 answer_verify；未通过则按缺口重答。"
        "禁止自造权威源；禁止把 query_platform_knowledge 当控件目录；禁止用心智卡代替查代码。"
    )
    return "\n".join(lines)


async def select_lookup_plan(
    question: str,
    page_data: str = "",
    *,
    llm_generate: Any = None,
) -> LookupPlan:
    """LLM 闭集选源；失败则保守默认。

    Args:
        question: 用户问句。
        page_data: 本轮 pageData 文本。
        llm_generate: 可注入的异步生成函数（测试 mock）；默认 facade sys_llm_generate。
    """
    q = (question or "").strip()
    if not q:
        return default_lookup_plan(reason="empty_question")

    page_summary = summarize_page_for_lookup(page_data)
    catalog = catalog_prompt_block()
    prompt = (
        "你是 aiPlat 顾问的取证路由器。根据用户问句，从闭集权威源中选出本轮应查阅的源（有序，1~4 个）。\n"
        "只输出 JSON：{\"sources\":[\"id\",...],\"reason\":\"一句中文\"}\n"
        "禁止输出其它文字；禁止使用闭集以外的 id。\n"
        "若问为何/怎么算/实现机制：优先 code_graph（可加 capability_graph），禁止选 constitution 或 wiki_controlled 当现行实现。\n\n"
        f"{catalog}\n\n"
        f"用户问句: {q[:500]}\n"
        f"页上下文（短）:\n{page_summary}\n"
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
        return bias_plan_for_mechanism(plan, q)
    except Exception as e:
        logger.warning("select_lookup_plan failed: %s", e)
        return bias_plan_for_mechanism(
            default_lookup_plan(reason=f"llm_error:{str(e)[:80]}"),
            q,
        )
