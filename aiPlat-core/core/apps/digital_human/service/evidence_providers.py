"""答链权威源：代码接线的 EvidenceProvider 注册表。

闭集 = 本表已注册且带 refetch 的 id；增源须加注册+实现，禁止人手 YAML when_to_use。
非目标：不开放 CRAG；不让模型自造源 id；不读 lookup_source_catalog.yaml。
入口：``list_providers`` / ``provider_ids`` / ``refetch_provider`` / ``catalog_prompt_lines``。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

_EXCERPT_MAX_DEFAULT = 400


@dataclass(frozen=True)
class EvidenceProvider:
    """已接线的一条权威源。

    Attributes:
        id: 源 id（选源/citation 闭集）。
        title: 短标题（机器可展示）。
        skill: 对应 Skill 名；空表示仅用已注入上下文。
        auto_hint: 一句机器短说明（非人手 when_to_use 散文）。
        kind: refetch 种类：page_clip / dom / brief / platform_knowledge；
            ``code_graph`` / ``capability_graph`` 按 id 直查图，不混手册目录。
        force_knowledge: 知识查询是否 force。
        include_system_truth: 是否附 code/capability 图短摘（通用 platform_knowledge）。
    """

    id: str
    title: str
    skill: str = ""
    auto_hint: str = ""
    kind: str = "page_clip"
    force_knowledge: bool = False
    include_system_truth: bool = False


# 能力出生即接线：有实现才进表。顺序即选源 prompt 列举顺序。
_PROVIDERS: Tuple[EvidenceProvider, ...] = (
    EvidenceProvider(
        id="page_dom",
        title="页面 DOM / 控件地图",
        skill="analyze_page",
        auto_hint="本轮可见控件与页签",
        kind="dom",
    ),
    EvidenceProvider(
        id="page_data",
        title="本页 pageData",
        auto_hint="本轮上报短实况",
        kind="page_clip",
    ),
    EvidenceProvider(
        id="brief",
        title="平台状态简报",
        auto_hint="运行时聚合的库存/健康短摘",
        kind="brief",
    ),
    EvidenceProvider(
        id="domain_yaml",
        title="业务域本体 YAML",
        skill="query_platform_knowledge",
        auto_hint="域必填字段与实体契约",
        kind="platform_knowledge",
        force_knowledge=True,
    ),
    EvidenceProvider(
        id="capabilities",
        title="CAPABILITIES / registry",
        skill="query_platform_knowledge",
        auto_hint="已登记能力与符号入口",
        kind="platform_knowledge",
    ),
    EvidenceProvider(
        id="wiki_controlled",
        title="受控 Wiki",
        skill="query_platform_knowledge",
        auto_hint="status=current 的受控库短摘",
        kind="platform_knowledge",
    ),
    EvidenceProvider(
        id="capability_graph",
        title="能力影响图",
        skill="query_platform_knowledge",
        auto_hint="现行能力登记与影响面",
        kind="platform_knowledge",
        force_knowledge=True,
        include_system_truth=True,
    ),
    EvidenceProvider(
        id="code_graph",
        title="代码图现行实现",
        skill="query_platform_knowledge",
        auto_hint="源码短摘中的现行实现",
        kind="platform_knowledge",
        force_knowledge=True,
        include_system_truth=True,
    ),
)


def list_providers(*, reload: bool = False) -> List[EvidenceProvider]:
    """返回已注册权威源（副本）。

    Args:
        reload: 保留参数以兼容旧 catalog API；注册表为代码常量，忽略。
    """
    _ = reload
    return list(_PROVIDERS)


def provider_ids() -> frozenset:
    """闭集 id 集合。"""
    return frozenset(p.id for p in _PROVIDERS)


def get_provider(source_id: str) -> Optional[EvidenceProvider]:
    """按 id 取 provider；未知则 None。

    Args:
        source_id: 源 id。
    """
    sid = (source_id or "").strip()
    for p in _PROVIDERS:
        if p.id == sid:
            return p
    return None


def providers_by_id() -> Dict[str, EvidenceProvider]:
    """id → EvidenceProvider。"""
    return {p.id: p for p in _PROVIDERS}


def catalog_prompt_lines(*, max_chars: int = 2200) -> str:
    """给选源 LLM 的短清单：仅 id/title/auto_hint/skill，无人写何时用散文。

    Args:
        max_chars: 截断上限。
    """
    lines = ["权威源闭集（只能从下列已接线 id 中选，禁止自造）:"]
    for p in _PROVIDERS:
        skill = p.skill or "（无 Skill，用已注入上下文）"
        hint = p.auto_hint or p.title
        lines.append(f"- {p.id}: {p.title}；通道: {hint}；Skill={skill}")
    blob = "\n".join(lines)
    if len(blob) > max_chars:
        return blob[:max_chars].rstrip() + "\n…"
    return blob


def _clip(text: str, n: int) -> str:
    t = (text or "").strip()
    if len(t) <= n:
        return t
    return t[:n].rstrip() + "…"


def refetch_provider(
    source_id: str,
    *,
    question: str = "",
    page_data: str = "",
    brief: str = "",
    excerpt_max: int = _EXCERPT_MAX_DEFAULT,
    page_map: Optional[Dict[str, Any]] = None,
    focus_labels: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """按注册表独立重查短摘。

    Args:
        source_id: 源 id。
        question: 用户问句（知识摘录用）。
        page_data: 本轮 pageData。
        brief: 平台简报。
        excerpt_max: 摘录上限。
        page_map: 结构化 DOM（page_dom 源优先）。
        focus_labels: 理解层勾选字段，page_clip 优先钉前。

    Returns:
        ok / excerpt / skipped / note / skill。
    """
    p = get_provider(source_id)
    if p is None:
        return {
            "ok": False,
            "excerpt": "",
            "skipped": False,
            "note": "illegal_source",
            "skill": "",
        }

    excerpt = ""
    note = ""
    try:
        if p.kind == "page_clip":
            from core.apps.digital_human.service.evidence_excerpt import (
                format_page_data_excerpt,
            )

            # 白话实况，禁止把页面地图 JSON 原样塞进审计摘
            excerpt = _clip(
                format_page_data_excerpt(
                    page_data or "",
                    max_chars=excerpt_max,
                    question=question,
                    page_map=page_map,
                    focus_labels=list(focus_labels or []) or None,
                ),
                excerpt_max,
            )
        elif p.kind == "dom":
            from core.apps.digital_human.service.evidence_excerpt import (
                format_dom_excerpt,
            )

            excerpt = _clip(
                format_dom_excerpt(
                    page_data or "",
                    max_chars=excerpt_max,
                    question=question,
                    page_map=page_map,
                ),
                excerpt_max,
            )
        elif p.kind == "brief":
            excerpt = _clip(brief or "", excerpt_max)
        elif p.id == "code_graph":
            # 审计重查须对源：只取代码图，勿混 CAPABILITIES 目录冒充实现
            from core.apps.digital_human.service.system_truth_excerpt import (
                excerpt_code_graph,
            )

            pack = excerpt_code_graph(question or "平台实现", max_chars=excerpt_max)
            excerpt = _clip(str(pack.get("excerpt") or ""), excerpt_max)
            if not excerpt and pack.get("notes"):
                note = ";".join(str(x) for x in (pack.get("notes") or [])[:3])
        elif p.id == "capability_graph":
            from core.apps.digital_human.service.system_truth_excerpt import (
                excerpt_capability_graph,
            )

            pack = excerpt_capability_graph(
                question or "平台能力", max_chars=excerpt_max
            )
            excerpt = _clip(str(pack.get("excerpt") or ""), excerpt_max)
            if not excerpt and pack.get("notes"):
                note = ";".join(str(x) for x in (pack.get("notes") or [])[:3])
        elif p.kind == "platform_knowledge":
            from core.apps.digital_human.service.query_platform_knowledge import (
                query_platform_knowledge,
            )

            pack = query_platform_knowledge(
                question or "平台怎么用",
                page_data=page_data or "",
                force=bool(p.force_knowledge),
                include_system_truth=True if p.include_system_truth else None,
            )
            excerpt = _clip(str(pack.get("excerpt") or ""), excerpt_max)
            if not excerpt and pack.get("notes"):
                note = ";".join(str(x) for x in (pack.get("notes") or [])[:3])
        else:
            note = "unhandled_kind"
    except Exception as e:
        logger.debug("refetch_provider %s failed: %s", p.id, e, exc_info=True)
        return {
            "ok": False,
            "excerpt": "",
            "skipped": False,
            "note": str(e)[:120],
            "skill": p.skill or "",
        }

    return {
        "ok": bool(excerpt.strip()),
        "excerpt": excerpt,
        "skipped": False,
        "note": note,
        "skill": p.skill or "",
    }


def skills_for_provider_ids(sources: Sequence[str]) -> List[str]:
    """由注册表 skill 字段推导必调 Skill（去重保序）。

    Args:
        sources: 已校验源 id。
    """
    by_id = providers_by_id()
    out: List[str] = []
    seen = set()
    for sid in sources:
        src = by_id.get(str(sid or "").strip())
        if not src or not src.skill or src.skill in seen:
            continue
        seen.add(src.skill)
        out.append(src.skill)
    return out
