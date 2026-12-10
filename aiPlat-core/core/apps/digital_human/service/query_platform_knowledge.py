"""受控查询平台知识：域本体 + CAPABILITIES/Wiki 短摘（非全库 CRAG）。

入口：``query_platform_knowledge``；与画面冲突时以画面/析页为准。
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_DOMAIN_EXCERPT_CHARS = 1800


def _load_domain_yaml_excerpt(domain_id: str, *, max_chars: int = _DOMAIN_EXCERPT_CHARS) -> str:
    """读取域 YAML 的类/必填字段/关系/推理路径摘要。

    Args:
        domain_id: 域 id。
        max_chars: 摘录上限。
    """
    did = (domain_id or "").strip()
    if not did:
        return ""
    import yaml

    roots: List[Path] = []
    ont = Path(os.path.expanduser(os.getenv("AIPLAT_ONTOLOGY_DIR", "~/.aiplat/ontologies")))
    if ont.is_dir():
        roots.append(ont)
    # .../aiPlat-core/core/apps/digital_human/service → parents[4]=aiPlat-core
    seed = Path(__file__).resolve().parents[4] / "workspace_seeds" / "ontologies"
    if seed.is_dir():
        roots.append(seed)
    raw = None
    for root in roots:
        fp = root / f"{did}.yaml"
        if fp.is_file():
            try:
                raw = yaml.safe_load(fp.read_text(encoding="utf-8"))
            except Exception:
                logger.debug("domain yaml load failed: %s", fp, exc_info=True)
                raw = None
            if isinstance(raw, dict):
                break
    if not isinstance(raw, dict):
        return ""
    lines: List[str] = [f"域 `{did}` 摘要："]
    name = str(raw.get("name") or did)
    lines.append(f"名称: {name}")
    classes = raw.get("classes") if isinstance(raw.get("classes"), dict) else {}
    if classes:
        labs = []
        req_lines: List[str] = []
        for cid, meta in list(classes.items())[:20]:
            lab = ""
            req: List[str] = []
            if isinstance(meta, dict):
                lab = str(meta.get("label") or "")
                raw_req = meta.get("required_fields")
                if isinstance(raw_req, list):
                    req = [str(x).strip() for x in raw_req if str(x).strip()][:16]
                elif isinstance(raw_req, dict):
                    req = [str(k).strip() for k in raw_req.keys() if str(k).strip()][:16]
            labs.append(f"{cid}" + (f"({lab})" if lab else ""))
            if req:
                label = f"{cid}" + (f"({lab})" if lab else "")
                req_lines.append(f"{label}: " + ", ".join(req))
        lines.append("类: " + "、".join(labs))
        if req_lines:
            lines.append("类必填字段:")
            lines.extend(f"- {r}" for r in req_lines[:16])
    props = raw.get("object_properties") if isinstance(raw.get("object_properties"), list) else []
    if props:
        rels = []
        for p in props[:20]:
            if isinstance(p, dict) and p.get("name"):
                rels.append(str(p.get("name")))
        if rels:
            lines.append("关系: " + "、".join(rels))
    paths = raw.get("reasoning_paths") if isinstance(raw.get("reasoning_paths"), dict) else {}
    if paths:
        plabs = []
        for pid, meta in list(paths.items())[:8]:
            lab = pid
            if isinstance(meta, dict) and meta.get("label"):
                lab = f"{pid}:{meta.get('label')}"
            plabs.append(str(lab))
        lines.append("推理路径: " + "、".join(plabs))
    text = "\n".join(lines)
    if len(text) > max_chars:
        return text[:max_chars].rstrip() + "…"
    return text


def _guess_domain_id(page_data: str, question: str) -> str:
    """从 pageData / 问句猜测当前域 id。"""
    raw = (page_data or "") + " " + (question or "")
    # 常见上报：当前域: xxx / currentDomain
    for key in ("当前域:", "currentDomain:", "域 "):
        idx = raw.find(key)
        if idx >= 0:
            frag = raw[idx + len(key) : idx + len(key) + 80]
            tok = frag.strip().split()[0] if frag.strip() else ""
            tok = tok.strip("；;，,。./")
            if tok and all(c.isalnum() or c in "-_" for c in tok):
                return tok
    return ""


def query_platform_knowledge(
    question: str,
    *,
    page_data: str = "",
    domain_id: str = "",
    page_has_glossary: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    """按需检索平台知识（域 + CAPABILITIES/受控 Wiki）。

    Args:
        question: 用户问句。
        page_data: 本轮页面注入。
        domain_id: 显式域 id；空则尝试从 pageData 猜。
        page_has_glossary: 本页是否已有 glossary（传给摘录门禁）。
        force: 强制产出摘录（画面操作题）。

    Returns:
        ok / excerpt / domain_id / notes。
    """
    from core.apps.digital_human.service.consultant_knowledge import (
        build_on_demand_pack,
        page_data_has_glossary,
    )

    q = (question or "").strip()
    did = (domain_id or "").strip() or _guess_domain_id(page_data, q)
    parts: List[str] = []
    notes: List[str] = []
    if did:
        dom = _load_domain_yaml_excerpt(did)
        if dom:
            parts.append(dom)
        else:
            notes.append(f"域 `{did}` YAML 未读到")
    has_g = page_has_glossary or page_data_has_glossary(page_data)
    pack = build_on_demand_pack(
        q or "平台怎么用",
        page_has_glossary=has_g and not force,
        force=force,
    )
    if pack:
        parts.append(pack)
    excerpt = "\n\n".join(parts).strip()
    if excerpt:
        excerpt = (
            "【受控知识摘录｜与画面冲突以画面/析页为准｜非全库 CRAG】\n" + excerpt
        )
    return {
        "ok": bool(excerpt),
        "excerpt": excerpt,
        "domain_id": did,
        "notes": notes,
    }
