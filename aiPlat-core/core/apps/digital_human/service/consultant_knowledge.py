"""顾问心智卡 + 按需 CAPABILITIES/registry/受控 Wiki（非开放 CRAG）。

非目标：不把心智卡当现行实现；机制题走代码图。受控 Wiki 过滤非现行 status。
入口：``load_constitution_card`` / ``build_on_demand_pack`` / ``wiki_allows_current_retrieval``。
"""
from __future__ import annotations

import logging
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from core.harness.knowledge.domain_router import DomainRouter

logger = logging.getLogger("aiplat.consultant_knowledge")

_HERE = Path(__file__).resolve().parent
_CONSTITUTION_PATH = _HERE / "consultant_constitution.md"

# service → digital_human → apps → core → aiPlat-core → workspace
_REPO_ROOT = _HERE.parents[4]

_MAX_CONSTITUTION_CHARS = 2200
_MAX_PACK_CHARS = 2800
_MAX_REGISTRY_LINES = 24
_WIKI_MAX_SNIPPETS = 2
_WIKI_MAX_CHARS = 800
_WIKI_PER_FILE_CHARS = 400
_WIKI_PREFIX = "Wiki短摘（手册；与简报/当前页冲突时以简报为准）"

# 手册类 collection 名（非 ontology domain id）；平台域由 _default_wiki_collections() 运行时解析。
_MANUAL_WIKI_COLLECTIONS: Tuple[str, ...] = (
    "AI_评估",
    "AI_Harness",
    "AI_Skill",
    "AI_Agent",
    "AI_RAG",
    "AI_Loop",
)


def _default_wiki_collections() -> Tuple[str, ...]:
    """默认 Wiki collection 白名单：平台域走 DomainRouter accessor（支持 AIPLAT_*_DOMAIN）。"""
    return (
        DomainRouter.system_domain(),
        *_MANUAL_WIKI_COLLECTIONS,
        DomainRouter().default_kb_domain(),
    )

_AUTO_STATS_BEGIN = "<!-- AUTO-STATS:BEGIN -->"
_AUTO_STATS_END = "<!-- AUTO-STATS:END -->"


def _repo_root() -> Path:
    env = (os.getenv("AIPLAT_REPO_ROOT") or "").strip()
    if env:
        p = Path(env).expanduser()
        if p.is_dir():
            return p
    return _REPO_ROOT


def _capabilities_path() -> Path:
    env = (os.getenv("AIPLAT_CAPABILITIES_PATH") or "").strip()
    if env:
        return Path(env).expanduser()
    return _repo_root() / "AIPLAT_CAPABILITIES.md"


def _registry_path() -> Path:
    return _repo_root() / "aiPlat-core" / "core" / "capability_registry.yaml"


def load_constitution_card(*, max_chars: int = _MAX_CONSTITUTION_CHARS) -> str:
    """Short stable mental model; facts still come from the live brief.

    Args:
        max_chars: max_chars 参数。
    """
    from core.apps.digital_human.service.consultant_reload import load_constitution_fresh

    return load_constitution_fresh(max_chars=max_chars)


def _wants_concept_pack(question: str) -> bool:
    q = (question or "").strip().lower()
    if len(q) < 2:
        return False
    # 本页异常（含「为什么…画面上两个客户」）→ 简报/pageData，禁止概念包拖慢顾问
    if _looks_page_symptom_question(question):
        return False
    # Inventory / screen / audit → brief only
    skip = (
        "有哪些", "几个", "列表", "清单", "这个画面", "当前页", "本页",
        "画面上", "页面上", "审核", "精简", "再说一遍", "叫我", "记住",
    )
    if any(s in q for s in skip) and not any(
        k in q for k in ("是什么", "怎么", "为何", "区别", "选模", "架构", "边界")
    ):
        return False
    triggers = (
        "是什么", "怎么用", "怎么做", "如何", "区别", "架构", "边界", "原理",
        "选模", "链路", "为什么", "能否", "可不可以", "支持", "什么是",
        "what is", "how to", "difference",
    )
    if any(t in q for t in triggers):
        return True
    return False


@lru_cache(maxsize=1)
def _capabilities_text() -> str:
    path = _capabilities_path()
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _auto_stats_excerpt(md: str, *, max_chars: int = 900) -> str:
    """AUTO-STATS 块原文，不当作按问题选章。"""
    if not md:
        return ""
    i, j = md.find(_AUTO_STATS_BEGIN), md.find(_AUTO_STATS_END)
    if i < 0 or j <= i:
        return ""
    body = md[i + len(_AUTO_STATS_BEGIN) : j].strip()
    if len(body) > max_chars:
        body = body[:max_chars].rstrip() + "\n…"
    return "CAPABILITIES AUTO-STATS（清单计数：人工确认/自动回执/待确认；自动回执≠接线认证）:\n" + body


def _capability_chapter_index(md: str) -> str:
    """只给章节目录，不按关键词抽某一章的能力表。"""
    heads: List[str] = []
    for line in md.splitlines():
        s = line.strip()
        if s.startswith("## ") and "、" in s:
            heads.append(s[3:].strip())
    if not heads:
        return ""
    return "能力章节目录（非该章全文，细节以代码与简报为准）:\n" + "\n".join(
        f"- {h}" for h in heads
    )


@lru_cache(maxsize=1)
def _registry_domain_catalog(*, limit: int = _MAX_REGISTRY_LINES) -> str:
    """域目录，不按问句子串碰 symbol/signature。"""
    path = _registry_path()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    rows: List[str] = []
    cur = ""
    section = ""
    for line in text.splitlines():
        m = re.match(r"^  ([a-z0-9-]+):\s*$", line)
        if m:
            cur = m.group(1)
            section = ""
            continue
        if cur and "section_name:" in line:
            section = line.split(":", 1)[-1].strip().strip("\"'")
            rows.append(f"{cur} — {section}" if section else cur)
            cur = ""
            if len(rows) >= limit:
                break
    if not rows:
        return ""
    return "capability_registry 域目录（非符号检索）:\n" + "\n".join(f"- {r}" for r in rows)


def _looks_page_symptom_question(question: str) -> bool:
    """本页异常/重复显示类问题：应走 pageData，勿因「为什么」拉 Wiki/CAPABILITIES。"""
    q = (question or "").strip()
    if len(q) < 4:
        return False
    on_screen = any(
        k in q
        for k in (
            "画面",
            "页面",
            "本页",
            "列表",
            "卡片",
            "新建了",
            "新建一个",
            "创建了",
        )
    )
    symptom = any(
        k in q
        for k in (
            "两个一样",
            "相同的两个",
            "一样的两个",
            "出现两个",
            "显示两个",
            "重复",
            "多出来",
            "重复客户",
            "两个客户",
        )
    )
    return on_screen and symptom


def _looks_page_field_question(question: str) -> bool:
    """True when the ask is about an on-screen field/term (prefer pageData + knowledge)."""
    q = (question or "").strip().lower()
    if len(q) < 2:
        return False
    if _looks_page_symptom_question(question):
        return True
    field_hints = (
        "什么意思",
        "是什么意思",
        "这个字段",
        "这个科目",
        "这个指标",
        "这个参数",
        "accuracy_claim",
        "gate_claim",
        "κ",
        "kappa",
    )
    if any(h in q for h in field_hints):
        return True
    design = ("怎么用", "架构", "区别", "选模", "链路", "系统", "原理", "边界", "如何")
    if ("是什么" in q or "什么是" in q) and not any(k in q for k in design):
        return True
    return False


def page_data_has_glossary(page_data: Optional[str]) -> bool:
    """检测 pageData 是否仍含已退役的 guideGlossary（防回潮漏报）。

    正常路径不应再注入名词表；本函数用于诚实门禁：若回潮出现，避免误贴
    「未上报」前缀。词义一律走知识层。

    Args:
        page_data: 上报的 pageData 文本或 JSON 串。
    """
    raw = page_data or ""
    if not raw:
        return False
    low = raw.lower()
    if "guideglossary" in low or "guide_glossary" in low:
        return True
    # 与 pageDataBridge PAGE_FIELD_LABELS.guideGlossary 对齐
    if "本页名词解释" in raw:
        return True
    return False


def _wiki_collections_allowlist() -> List[str]:
    """Resolve Wiki collection allowlist.

    - Env unset → built-in defaults (later intersected with disk).
    - Env set to empty / whitespace → disabled (no Wiki short excerpts).
    - Env set to comma list → that list only.
    """
    raw = os.getenv("AIPLAT_CONSULTANT_WIKI_COLLECTIONS")
    if raw is not None:
        return [x.strip() for x in raw.split(",") if x.strip()]
    return list(_default_wiki_collections())


def _wiki_root() -> Path:
    try:
        from core.utils.paths import get_aiplat_home

        return Path(get_aiplat_home()) / "wiki" / "collections"
    except Exception:
        return Path.home() / ".aiplat" / "wiki" / "collections"


def _question_tokens(question: str) -> List[str]:
    """Latin words + CJK n-grams (2–4) so space-less Chinese still matches stems."""
    q = (question or "").strip().lower()
    q = re.sub(r"[？?！!。；;：:，,、/（）()【】\[\]\"']+", " ", q)
    parts = [p for p in re.split(r"\s+", q) if p]
    out: List[str] = []
    seen = set()

    def _add(tok: str) -> None:
        if tok and tok not in seen:
            seen.add(tok)
            out.append(tok)

    for t in parts:
        if re.search(r"[\u4e00-\u9fff]", t):
            if len(t) >= 2:
                _add(t)
            for n in (2, 3, 4):
                for i in range(0, max(0, len(t) - n + 1)):
                    _add(t[i : i + n])
        elif len(t) >= 3:
            _add(t)
    return out


# 受控 Wiki：明示非现行 status 的页面不进顾问检索（文档分仓第一步）
_WIKI_NON_CURRENT_STATUS = frozenset(
    {
        "design",
        "draft",
        "roadmap",
        "planned",
        "target",
        "deprecated",
        "expired",
        "archive",
        "archived",
        "wip",
        "proposal",
    }
)


def _wiki_frontmatter_status(text: str) -> str:
    """从 Markdown YAML frontmatter 读 status（小写）；无则空串。

    Args:
        text: 文件全文。
    """
    raw = (text or "").lstrip()
    if not raw.startswith("---"):
        return ""
    end = raw.find("\n---", 3)
    if end == -1:
        return ""
    block = raw[3:end]
    for ln in block.splitlines():
        s = ln.strip()
        if s.lower().startswith("status:"):
            return s.split(":", 1)[1].strip().strip("\"'").lower()
    return ""


def wiki_allows_current_retrieval(path: Path) -> bool:
    """页面是否可作为「现行真相」检索语料。

    无 status 或缺 frontmatter → 放行（兼容存量）；明示设计/草案/过期等 → 拒绝。

    Args:
        path: Wiki md 路径。
    """
    try:
        head = path.read_text(encoding="utf-8", errors="ignore")[:2048]
    except OSError:
        return False
    status = _wiki_frontmatter_status(head)
    if not status:
        return True
    return status not in _WIKI_NON_CURRENT_STATUS


def _score_wiki_file(path: Path, tokens: Sequence[str]) -> int:
    stem = path.stem.lower()
    name = path.name.lower()
    score = 0
    for t in tokens:
        if len(t) < 2:
            continue
        if t in stem or t in name:
            # Prefer longer overlaps
            score += min(len(t), 4)
    if score <= 0:
        return 0
    # Light body peek (first 1KB) for extra hits without reading whole files
    try:
        head = path.read_text(encoding="utf-8", errors="ignore")[:1024].lower()
    except OSError:
        return score
    for t in tokens:
        if len(t) >= 2 and t in head:
            score += 1
    return score


def _snip_wiki_md(path: Path, *, max_chars: int) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""
    if not text:
        return ""
    # Drop YAML frontmatter if present
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            text = text[end + 4 :].strip()
    lines = [ln for ln in text.splitlines() if ln.strip()]
    blob = "\n".join(lines)
    if len(blob) > max_chars:
        blob = blob[:max_chars].rstrip() + "…"
    return blob


def build_controlled_wiki_excerpts(
    question: str,
    *,
    budget: int = _WIKI_MAX_CHARS,
) -> str:
    """Allowlisted Wiki short excerpts for Layer B. Empty if disabled / no hit.

    Args:
        question: question 参数。
        budget: budget 参数。
    """
    if budget <= 0:
        return ""
    allow = _wiki_collections_allowlist()
    if not allow:
        return ""
    root = _wiki_root()
    if not root.is_dir():
        return ""
    tokens = _question_tokens(question)
    if not tokens:
        return ""
    scored: List[Tuple[int, Path, str]] = []
    for coll in allow:
        cdir = root / coll
        if not cdir.is_dir():
            continue
        try:
            files = sorted(cdir.glob("*.md"))
        except OSError:
            continue
        for fp in files:
            if fp.name.lower() in ("readme.md", "index.md"):
                continue
            # 设计稿/草案/过期等明示 status → 不进现行检索
            if not wiki_allows_current_retrieval(fp):
                continue
            sc = _score_wiki_file(fp, tokens)
            if sc <= 0:
                continue
            scored.append((sc, fp, coll))
    if not scored:
        return ""
    scored.sort(key=lambda x: (-x[0], x[1].name))
    parts: List[str] = [_WIKI_PREFIX + ":"]
    used = 0
    for _, fp, coll in scored[:_WIKI_MAX_SNIPPETS]:
        room = min(_WIKI_PER_FILE_CHARS, budget - used)
        if room < 80:
            break
        body = _snip_wiki_md(fp, max_chars=room)
        if not body:
            continue
        block = f"[{coll}/{fp.stem}]\n{body}"
        parts.append(block)
        used += len(block)
        if used >= budget:
            break
    if len(parts) <= 1:
        return ""
    blob = "\n\n".join(parts)
    if len(blob) > budget + len(_WIKI_PREFIX) + 8:
        blob = blob[: budget + len(_WIKI_PREFIX) + 8].rstrip() + "\n…"
    return blob


def _wants_capabilities_catalog(question: str) -> bool:
    """仅当用户显式要能力清单/统计时才灌 AUTO-STATS/章节目录。

    Args:
        question: 用户问句。
    """
    q = (question or "").strip()
    if len(q) < 2:
        return False
    keys = (
        "能力清单",
        "CAPABILITIES",
        "能力章节",
        "能力目录",
        "有哪些能力",
        "能力统计",
        "AUTO-STATS",
        "登记了多少",
        "能力表有多少",
    )
    return any(k in q for k in keys)


def build_on_demand_pack(
    question: str,
    *,
    max_chars: int = _MAX_PACK_CHARS,
    force: bool = False,
    page_has_glossary: bool = False,
    skip_wiki: bool = False,
) -> str:
    """概念问：默认只给命中的受控 Wiki；禁止无检索词时灌整本 CAPABILITIES 目录。

    Args:
        question: question 参数。
        max_chars: max_chars 参数。
        force: 是否强制。
        page_has_glossary: page_has_glossary 参数。
        skip_wiki: skip_wiki 参数。
    """
    catalog_ask = _wants_capabilities_catalog(question)
    # 显式要能力清单时放行；其余仍走概念包门（「有哪些」清单类默认跳过）
    if not force and not _wants_concept_pack(question) and not catalog_ask:
        return ""
    # Layer A wins: 若回潮仍有 glossary 且问字段/词义 → 勿灌 Layer B
    if page_has_glossary and _looks_page_field_question(question) and not force:
        return ""
    # 为什么：曾对「怎么做/热路径」也灌 AUTO-STATS+章节目录，违反 DOM/图/文档原则
    parts: List[str] = [
        "按需能力摘录（若与简报冲突，以简报/当前页为准；✅≠已认证）:"
    ]
    used = 0
    if catalog_ask:
        md = _capabilities_text()
        for chunk in (_auto_stats_excerpt(md), _capability_chapter_index(md)):
            if not chunk:
                continue
            parts.append(chunk)
            used += len(chunk)
            if used >= max_chars:
                break
        reg = _registry_domain_catalog()
        if reg and used < max_chars:
            chunk = reg[: max_chars - used]
            parts.append(chunk)
            used += len(chunk)
    if not skip_wiki and used < max_chars:
        wiki_budget = min(_WIKI_MAX_CHARS, max_chars - used)
        wiki = build_controlled_wiki_excerpts(question, budget=wiki_budget)
        if wiki:
            parts.append(wiki)
            used += len(wiki)
    if len(parts) <= 1:
        return ""
    blob = "\n\n".join(parts)
    if len(blob) > max_chars:
        blob = blob[:max_chars].rstrip() + "\n…"
    return blob

_GENERIC_DISCLAIMER = "通用说明，非 aiPlat 既有"

# High-precision external topics only — never Skill/Agent/选模 (those are platform).
_EXTERNAL_GENERIC_HINTS: Tuple[str, ...] = (
    "oss", "s3", "对象存储", "minio",
    "kubernetes", "k8s", "docker compose", "dockerfile",
    "pytorch", "tensorflow", "huggingface", "transformer架构", "注意力机制",
    "langchain", "llamaindex", "llama index",
    "向量数据库是什么", "什么是embedding", "什么是 embedding",
    "redis缓存", "kafka", "rabbitmq", "graphql",
    "微服务架构", "ci/cd", "devops", "敏捷开发",
    "rest api设计", "openapi设计", "jwt是什么", "oauth是什么",
    "prompt工程通用", "提示词工程通用",
)

_PLATFORM_ANSWER_MARKERS: Tuple[str, ...] = (
    "简报未见",
    "平台实况",
    "当前页",
    "工作区 Agent",
    "工作区 Skill",
    "unified_pipeline",
    "platform_consultant",
    "/app/",
    "/workspace/",
    "/core/",
    "/infra/",
    "/diagnostics/",
    "/governance",
    "/approval",
    "/ontology",
    "/knowledge/",
    "→ /",
)

_PLATFORM_QUESTION_MARKERS: Tuple[str, ...] = (
    "aiplat",
    "小朱",
    "工作区",
    "应用工厂",
    "本平台",
    "简报",
    "这个画面",
    "当前页",
    "有哪些",
    "选模",
    "/workspace",
    "/app/factory",
    "skill",
    "agent",
    "审核",
)


def looks_external_generic_question(question: str) -> bool:
    """True when the user asks industry/generic knowledge, not aiPlat inventory.

    Args:
        question: question 参数。
    """
    q = (question or "").strip().lower()
    if len(q) < 2:
        return False
    if any(m in q for m in _PLATFORM_QUESTION_MARKERS):
        return False
    return any(h in q for h in _EXTERNAL_GENERIC_HINTS)


def answer_cites_platform(answer: str) -> bool:
    """answer_cites_platform。

    Args:
        answer: answer 参数。
    """
    a = answer or ""
    return any(m in a for m in _PLATFORM_ANSWER_MARKERS)


def ensure_generic_disclaimer(
    answer: str,
    question: str,
    *,
    page_only: bool = False,
) -> str:
    """Prepend 通用说明 when a generic answer forgot the required label.

    Args:
        answer: answer 参数。
        question: question 参数。
        page_only: page_only 参数。
    """
    raw = (answer or "").strip()
    if not raw or page_only:
        return answer
    if _GENERIC_DISCLAIMER in raw:
        return answer
    if answer_cites_platform(raw):
        return answer
    if not looks_external_generic_question(question):
        return answer
    return f"（{_GENERIC_DISCLAIMER}）\n\n{raw}"


_UNREPORTED_FIELD_NOTE = "本页未上报科目"
_UNREPORTED_FIELD_PREFIX = (
    "本页未上报该科目的结构化释义；以下仅按菜单用途或通识说明，勿当作本页字段核验。"
)


def ensure_unreported_page_field_note(
    answer: str,
    question: str,
    *,
    page_data: str = "",
) -> str:
    """字段/词义题且本页无短实况/画布 HowTo 时，前置「未上报」诚实说明。

    Args:
        answer: 当前答文。
        question: 用户问句。
        page_data: 上报 pageData（用于检测回潮 glossary 或画布 HowTo）。
    """
    raw = (answer or "").strip()
    if not raw:
        return answer
    if _UNREPORTED_FIELD_NOTE in raw or "未上报该科目" in raw:
        return answer
    if not _looks_page_field_question(question):
        return answer
    if page_data_has_glossary(page_data):
        return answer
    # 遗留 pageData「…怎么改」标签仍算本页已上报，避免误贴未上报前缀
    if any(
        marker in (page_data or "")
        for marker in (
            "怎么改:",
            "怎么做:",
            "怎么改：",
            "怎么做：",
            "reasoningpathhowto",
            "fillrelationhowto",
            "structurehowto",
            "plothowto",
        )
    ):
        return answer
    try:
        from core.apps.digital_human.service.platform_status_brief import page_data_has_live_facts

        if page_data_has_live_facts(page_data):
            return answer
    except Exception:
        logger.debug("live facts check failed", exc_info=True)
    return f"{_UNREPORTED_FIELD_PREFIX}\n\n{raw}"


def clear_knowledge_caches(*, reset_reload: bool = True) -> None:
    """Drop CAPABILITIES/brief caches; optionally reset AGENT.md mtime tracker.

    Args:
        reset_reload: reset_reload 参数。
    """
    if reset_reload:
        try:
            from core.apps.digital_human.service.consultant_reload import clear_reload_cache

            clear_reload_cache()
        except Exception:
            logger.debug("clear reload cache failed", exc_info=True)
    _capabilities_text.cache_clear()
    _registry_domain_catalog.cache_clear()
    try:
        from core.apps.digital_human.service.platform_status_brief import clear_brief_cache

        clear_brief_cache()
    except Exception:
        logger.debug("clear brief cache failed", exc_info=True)
