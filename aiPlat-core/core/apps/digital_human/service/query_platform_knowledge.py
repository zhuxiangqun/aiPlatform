"""受控查询平台知识：域本体 + CAPABILITIES/Wiki + 代码/能力图现行短摘（非全库 CRAG）。

入口：``query_platform_knowledge``；与画面冲突时以画面/析页为准。
机制题优先代码图/能力图现行实现，不靠心智卡抄规则。
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_DOMAIN_EXCERPT_CHARS = 1800
_TRUTH_EXCERPT_CHARS = 2000

# 问「怎么算/为何/机制/实现」时强制附带系统现行摘录
# 仅用于「已调用 query_platform_knowledge」时是否 skip Wiki / 附 system_truth。
# 禁止用口语「为什么/为何」——会把本页 UI 题误判成机制题。
# 选源主路径不读本表（无 bias_plan 硬塞 graph）。
_MECHANISM_HINTS = (
    "怎么算",
    "如何计算",
    "怎么来的",
    "处理逻辑",
    "源码",
    "实现机制",
    "启发式",
    "resolveCustomer",
    "建议业务域",
    "建议域",
)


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


def is_mechanism_question(question: str) -> bool:
    """问句是否在问「怎么算/为何/实现」等现行机制（应以代码图为准）。

    Args:
        question: 用户问句。
    """
    q = question or ""
    return any(h in q for h in _MECHANISM_HINTS)


def _wants_system_truth(question: str, *, force: bool) -> bool:
    """机制/实现类问题或 force 时附带代码图/能力图。"""
    if force:
        return True
    return is_mechanism_question(question)


def query_platform_knowledge(
    question: str,
    *,
    page_data: str = "",
    domain_id: str = "",
    page_has_glossary: bool = False,
    force: bool = False,
    include_system_truth: Optional[bool] = None,
) -> Dict[str, Any]:
    """按需检索平台知识（域 + CAPABILITIES/受控 Wiki + 可选代码/能力图）。

    Args:
        question: 用户问句。
        page_data: 本轮页面注入。
        domain_id: 显式域 id；空则尝试从 pageData 猜。
        page_has_glossary: 本页是否仍含已退役 glossary（传给摘录门禁，防回潮）。
        force: 强制产出摘录（画面操作题 / 取证提示）。
        include_system_truth: 是否附带代码图/能力图；None 时按问句启发式。

    Returns:
        ok / excerpt / domain_id / notes / system_truth。
    """
    from core.apps.digital_human.service.consultant_knowledge import (
        build_on_demand_pack,
        page_data_has_glossary,
    )

    q = (question or "").strip()
    did = (domain_id or "").strip() or _guess_domain_id(page_data, q)
    parts: List[str] = []
    notes: List[str] = []
    truth_meta: Dict[str, Any] = {}

    want_truth = (
        include_system_truth
        if include_system_truth is not None
        else _wants_system_truth(q, force=force)
    )
    if want_truth:
        try:
            from core.apps.digital_human.service.system_truth_excerpt import (
                excerpt_system_truth,
            )

            truth_meta = excerpt_system_truth(q or "平台实现", max_chars=_TRUTH_EXCERPT_CHARS)
            if truth_meta.get("excerpt"):
                # 现行实现放前：机制题先看代码，再看手册短摘
                parts.append(str(truth_meta["excerpt"]))
            else:
                notes.extend(list(truth_meta.get("code", {}).get("notes") or [])[:2])
                notes.extend(list(truth_meta.get("capability", {}).get("notes") or [])[:2])
        except Exception:
            logger.debug("system_truth_excerpt failed", exc_info=True)
            notes.append("system_truth_failed")

    if did:
        dom = _load_domain_yaml_excerpt(did)
        if dom:
            parts.append(dom)
        else:
            notes.append(f"域 `{did}` YAML 未读到")
    has_g = page_has_glossary or page_data_has_glossary(page_data)
    # 为什么：有 pageData 的画面操作/点名控件题应走 DOM+Agent，禁再灌概念 pack
    on_page_howto = False
    if (page_data or "").strip() and q:
        try:
            from core.apps.digital_human.service.page_guides import (
                control_needles_from_question,
                is_screen_howto_question,
            )

            on_page_howto = is_screen_howto_question(q) or bool(
                control_needles_from_question(q)
            )
        except Exception:
            logger.debug("on_page_howto detect failed", exc_info=True)
    pack = ""
    if on_page_howto:
        notes.append("skipped_pack_on_page_howto")
    else:
        # 仅机制题跳 Wiki（勿绑 force：Skill 常 force=true，概念题仍需受控 Wiki）
        pack = build_on_demand_pack(
            q or "平台怎么用",
            page_has_glossary=has_g and not force,
            force=force,
            skip_wiki=is_mechanism_question(q),
        )
    if pack:
        parts.append(pack)
    excerpt = "\n\n".join(parts).strip()
    if excerpt and not excerpt.startswith("【"):
        excerpt = (
            "【受控知识摘录｜与画面冲突以画面/析页为准｜非全库 CRAG】\n" + excerpt
        )
    elif excerpt and "【代码图现行摘录" in excerpt and "【受控知识摘录" not in excerpt:
        # 仅有代码摘录时仍标明受控边界
        pass
    return {
        "ok": bool(excerpt),
        "excerpt": excerpt,
        "domain_id": did,
        "notes": notes,
        "system_truth": truth_meta,
    }
