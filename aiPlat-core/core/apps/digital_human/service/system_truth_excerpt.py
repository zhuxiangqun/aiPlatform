"""从代码图 / 能力图抽取「现行实现」短摘（非文档向量、非心智卡拷贝）。

非目标：不开放全库 Wiki/CRAG；不把业务启发写进 Layer B 文案。
入口：``excerpt_code_graph`` / ``excerpt_capability_graph`` / ``excerpt_system_truth``。
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

logger = logging.getLogger(__name__)

# 检索同义词：中文产品词 → 代码符号/路径片段（索引，不是业务规则正文）
_QUERY_SYNONYMS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("建议业务域", ("resolveCustomerOntologies", "fdeTypes")),
    ("建议域", ("resolveCustomerOntologies", "fdeTypes")),
    ("已选业务域", ("hasDomain", "domainId")),
    ("选模", ("best_model_for_purpose", "unified_pipeline")),
)

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")


def _repo_root() -> Path:
    from core.harness.knowledge.code_graph import repo_root

    return repo_root()


def _search_terms(question: str) -> List[str]:
    """从问句抽出检索词（英文标识 + 同义词映射）。"""
    q = (question or "").strip()
    terms: List[str] = []
    seen = set()

    def _add(t: str) -> None:
        t = (t or "").strip()
        if len(t) < 2:
            return
        key = t.lower()
        if key in seen:
            return
        seen.add(key)
        terms.append(t)

    for needle, syns in _QUERY_SYNONYMS:
        if needle in q:
            for s in syns:
                _add(s)
    for m in _IDENT_RE.findall(q):
        _add(m)
    return terms[:12]


def _slice_source(path: Path, start_line: int, *, max_lines: int = 60) -> str:
    """从 start_line 起截一段符号正文（到下一顶层声明或上限）。"""
    if start_line < 1 or not path.is_file():
        return ""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    i = start_line - 1
    if i >= len(lines):
        return ""
    out = [lines[i]]
    # 简单括号深度：函数/块结束即停；亦在下一 export/function/def/class 处停
    depth = lines[i].count("{") - lines[i].count("}")
    depth += lines[i].count("(") - lines[i].count(")")
    end_pat = re.compile(
        r"^(export\s+(async\s+)?function|export\s+const|export\s+function|"
        r"function\s+\w+|async\s+def\s+|def\s+\w+|class\s+\w+)"
    )
    for j in range(i + 1, min(len(lines), i + max_lines)):
        ln = lines[j]
        if j > i and depth <= 0 and end_pat.match(ln.strip()):
            break
        if j > i and depth <= 0 and ln.strip() and not ln.startswith((" ", "\t")):
            # Python/顶格结束
            if ln.startswith(("def ", "async def ", "class ", "@")):
                break
        out.append(ln)
        depth += ln.count("{") - ln.count("}")
        depth += ln.count("(") - ln.count(")")
        if depth < 0:
            depth = 0
        if j > i and depth == 0 and ("}" in ln or ln.strip() == ")"):
            # TS/JS 块刚闭合
            if ln.rstrip().endswith("}") or ln.rstrip().endswith("};"):
                break
    return "\n".join(out).rstrip()


def excerpt_code_graph(
    question: str,
    *,
    max_chars: int = 1600,
    limit_hits: int = 4,
) -> Dict[str, Any]:
    """从 code_graph.db 检索符号并附源码短摘。

    Args:
        question: 用户问句。
        max_chars: 摘录总长上限。
        limit_hits: 最多采纳几条命中。

    Returns:
        ok / excerpt / hits / notes。
    """
    from core.harness.knowledge.code_graph_persist import has_cache, init_db, search_symbols

    notes: List[str] = []
    terms = _search_terms(question)
    if not terms:
        return {"ok": False, "excerpt": "", "hits": [], "notes": ["no_search_terms"]}

    try:
        init_db()
        if not has_cache():
            return {
                "ok": False,
                "excerpt": "",
                "hits": [],
                "notes": ["code_graph_empty"],
            }
    except Exception:
        logger.debug("code_graph init failed", exc_info=True)
        return {"ok": False, "excerpt": "", "hits": [], "notes": ["code_graph_unavailable"]}

    hits: List[Dict[str, Any]] = []
    seen_keys = set()
    for term in terms:
        for row in search_symbols(term, limit=8):
            key = (row.get("file_path"), row.get("name"), row.get("line"))
            if key in seen_keys:
                continue
            seen_keys.add(key)
            hits.append(row)
            if len(hits) >= limit_hits:
                break
        if len(hits) >= limit_hits:
            break

    if not hits:
        notes.append("code_graph_no_hit")
        return {"ok": False, "excerpt": "", "hits": [], "notes": notes}

    root = _repo_root()
    blocks: List[str] = [
        "【代码图现行摘录｜实现以源码为准｜非文档叙述】",
    ]
    used = 0
    for h in hits:
        rel = str(h.get("file_path") or "")
        name = str(h.get("name") or "")
        kind = str(h.get("kind") or "")
        line = int(h.get("line") or 0)
        abs_p = (root / rel).resolve() if rel else None
        body = _slice_source(abs_p, line) if abs_p else ""
        header = f"- `{rel}` :: {kind} `{name}` @L{line}"
        chunk = header if not body else f"{header}\n```\n{body}\n```"
        if used + len(chunk) + 1 > max_chars:
            remain = max_chars - used - 20
            if remain > 80:
                blocks.append(chunk[:remain].rstrip() + "…")
            break
        blocks.append(chunk)
        used += len(chunk) + 1

    excerpt = "\n".join(blocks).strip()
    return {
        "ok": bool(excerpt),
        "excerpt": excerpt,
        "hits": hits,
        "notes": notes,
    }


def excerpt_capability_graph(
    question: str,
    *,
    max_chars: int = 800,
    limit_hits: int = 5,
) -> Dict[str, Any]:
    """从 cap_graph.db 按 label/id 子串检索能力节点（只读）。

    Args:
        question: 用户问句。
        max_chars: 摘录上限。
        limit_hits: 命中上限。

    Returns:
        ok / excerpt / hits / notes。
    """
    from core.harness.knowledge.cap_graph_persist import has_cache, init_db, load_nodes

    terms = _search_terms(question)
    # 也用中文原词扫 label
    q = (question or "").strip()
    extra = [t for t in ("建议业务域", "选模", "Skill", "Agent") if t in q]
    for t in extra:
        if t not in terms:
            terms.append(t)
    if not terms:
        return {"ok": False, "excerpt": "", "hits": [], "notes": ["no_search_terms"]}

    try:
        init_db()
        if not has_cache():
            return {
                "ok": False,
                "excerpt": "",
                "hits": [],
                "notes": ["capability_graph_empty"],
            }
        nodes = load_nodes()
    except Exception:
        logger.debug("capability_graph load failed", exc_info=True)
        return {
            "ok": False,
            "excerpt": "",
            "hits": [],
            "notes": ["capability_graph_unavailable"],
        }

    hits: List[Dict[str, Any]] = []
    for nid, n in nodes.items():
        label = str(n.get("label") or "")
        raw_id = str(n.get("raw_id") or "")
        blob = f"{nid} {label} {raw_id}".lower()
        if any(t.lower() in blob for t in terms):
            hits.append(
                {
                    "id": nid,
                    "label": label[:80],
                    "type": str(n.get("type") or ""),
                    "path": str(n.get("path") or "")[:120],
                }
            )
            if len(hits) >= limit_hits:
                break

    if not hits:
        return {"ok": False, "excerpt": "", "hits": [], "notes": ["capability_graph_no_hit"]}

    lines = ["【能力图现行摘录｜登记节点｜非全库 Wiki】"]
    for h in hits:
        lines.append(
            f"- {h.get('type')}: `{h.get('id')}` "
            f"{h.get('label')}"
            + (f" @ {h.get('path')}" if h.get("path") else "")
        )
    excerpt = "\n".join(lines)
    if len(excerpt) > max_chars:
        excerpt = excerpt[:max_chars].rstrip() + "…"
    return {"ok": True, "excerpt": excerpt, "hits": hits, "notes": []}


def excerpt_system_truth(question: str, *, max_chars: int = 2000) -> Dict[str, Any]:
    """合并代码图 + 能力图短摘。

    Args:
        question: 用户问句。
        max_chars: 总摘录上限。

    Returns:
        ok / excerpt / code / capability。
    """
    code_budget = max(400, int(max_chars * 0.7))
    cap_budget = max(200, max_chars - code_budget)
    code = excerpt_code_graph(question, max_chars=code_budget)
    cap = excerpt_capability_graph(question, max_chars=cap_budget)
    parts = []
    if code.get("excerpt"):
        parts.append(str(code["excerpt"]))
    if cap.get("excerpt"):
        parts.append(str(cap["excerpt"]))
    excerpt = "\n\n".join(parts).strip()
    if len(excerpt) > max_chars:
        excerpt = excerpt[:max_chars].rstrip() + "…"
    return {
        "ok": bool(excerpt),
        "excerpt": excerpt,
        "code": code,
        "capability": cap,
    }
