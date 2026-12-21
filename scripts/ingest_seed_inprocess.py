#!/usr/bin/env python3
"""In-process ontology engine ingest (no HTTP / uvicorn).

对齐 ``POST /api/core/ontology/engine/process-and-write``：
``load_engine`` → ``process_chunks`` → 可选 ``write_page``。

与 ``quick_seed.py``（直写 Graph/Wiki ABox）互补；本脚本走全量引擎管线。
结构化 ``~/.aiplat/seed_data/{domain}.json`` 的 entities 会合成文本块喂引擎
（引擎入口是 text/chunks，不是实体表直插）。

Usage:
  PYTHONPATH=aiPlat-core python3 scripts/ingest_seed_inprocess.py --domain lock-service
  PYTHONPATH=aiPlat-core python3 scripts/ingest_seed_inprocess.py --all --no-write
  PYTHONPATH=aiPlat-core python3 scripts/ingest_seed_inprocess.py --domain X --text-file ./doc.txt
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

logger = logging.getLogger("ingest_seed_inprocess")

SEED_DIR = Path(os.path.expanduser("~/.aiplat/seed_data"))


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _ensure_pythonpath() -> None:
    """Ensure aiPlat-core is importable when run from workspace root."""
    core = _repo_root() / "aiPlat-core"
    core_s = str(core)
    if core.is_dir() and core_s not in sys.path:
        sys.path.insert(0, core_s)


def _load_seed_json(domain_id: str) -> Optional[Dict[str, Any]]:
    """Load optional seed JSON for domain.

    Args:
        domain_id: 域 ID。
    """
    path = SEED_DIR / f"{domain_id}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("seed json load failed domain=%s: %s", domain_id, exc)
        return None


def _entities_to_text(domain_id: str, data: Dict[str, Any]) -> str:
    """Synthesize engine input text from seed entities/relations.

    Args:
        domain_id: 域 ID。
        data: seed JSON。
    """
    lines: List[str] = [
        f"Domain seed for {domain_id}.",
        str(data.get("description") or "").strip(),
    ]
    for ent in data.get("entities") or []:
        if not isinstance(ent, dict):
            continue
        name = ent.get("name") or ent.get("id") or ent.get("title") or ""
        etype = ent.get("type") or ent.get("class") or ""
        desc = ent.get("description") or ent.get("summary") or ""
        lines.append(f"Entity {name} ({etype}): {desc}".strip())
    for rel in data.get("relations") or []:
        if not isinstance(rel, dict):
            continue
        src = rel.get("source") or rel.get("from") or ""
        dst = rel.get("target") or rel.get("to") or ""
        rtype = rel.get("type") or rel.get("relation") or "related_to"
        lines.append(f"Relation {src} -[{rtype}]-> {dst}")
    text = "\n".join(ln for ln in lines if ln)
    return text.strip() or f"Empty seed placeholder for domain {domain_id}."


async def ingest_domain_inprocess(
    domain_id: str,
    *,
    text: str = "",
    text_file: str = "",
    auto_write: bool = True,
    collection_id: str = "",
    doc_id: str = "",
) -> Dict[str, Any]:
    """Run OntologyEngine process-and-write without HTTP.

    Args:
        domain_id: 域 ID（须已安装 ontology YAML）。
        text: 直接文本；空则从 seed JSON / text_file 推导。
        text_file: 可选文本文件路径。
        auto_write: 是否写 Wiki 页。
        collection_id: Wiki collection；空则用 domain_id。
        doc_id: 文档 ID。

    Returns:
        引擎结果 dict + written_pages；失败含 ``error``。
    """
    _ensure_pythonpath()
    from core.harness.ontology_engine.engine import load_engine
    from core.harness.knowledge.wiki_engine import write_page

    body = (text or "").strip()
    if not body and text_file:
        path = Path(text_file).expanduser()
        body = path.read_text(encoding="utf-8").strip()
    if not body:
        seed = _load_seed_json(domain_id)
        if seed is None:
            return {
                "error": True,
                "message": (
                    f"No text and no seed file at {SEED_DIR / (domain_id + '.json')}; "
                    "pass --text-file or generate seeds via seed_wiki.py"
                ),
            }
        body = _entities_to_text(domain_id, seed)

    engine = load_engine(domain_id)
    if engine is None:
        return {"error": True, "message": f"Domain '{domain_id}' not found (load_engine)"}

    cid = (collection_id or domain_id).strip() or domain_id
    chunks = [{"id": "chunk-0", "text": body, "entities": []}]
    result = await engine.process_chunks(chunks, doc_id=doc_id or f"seed-{domain_id}")

    written: List[str] = []
    if auto_write and getattr(result, "instances", None):
        for inst in result.instances:
            fm = inst.get("frontmatter", {}) if isinstance(inst, dict) else {}
            if not isinstance(fm, dict):
                continue
            title = str(fm.get("title") or "").strip()
            if not title:
                continue
            try:
                await write_page(
                    title=title,
                    body=fm.get("body", "") or str(fm.get("description", "") or ""),
                    category=fm.get("category", "entities"),
                    collection_id=cid,
                    tags=list(fm.get("tags", []) or []),
                    summary=str(fm.get("summary", "") or ""),
                )
                written.append(title)
            except Exception:
                logger.warning("write_page failed title=%s", title, exc_info=True)

    out = result.to_dict() if hasattr(result, "to_dict") else {"ok": True}
    if isinstance(out, dict):
        out["written_pages"] = written
        out["written_count"] = len(written)
        out["domain_id"] = domain_id
        out["in_process"] = True
    return out if isinstance(out, dict) else {"result": out, "written_pages": written}


def _list_seed_domains() -> List[str]:
    if not SEED_DIR.is_dir():
        return []
    return sorted(p.stem for p in SEED_DIR.glob("*.json"))


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI 入口。

    Args:
        argv: 参数列表；默认 sys.argv[1:]。
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--domain", help="Single domain ID")
    ap.add_argument("--all", action="store_true", help="All domains with seed JSON")
    ap.add_argument("--text-file", default="", help="Optional raw text file for engine")
    ap.add_argument("--collection", default="", help="Wiki collection_id (default=domain)")
    ap.add_argument("--no-write", action="store_true", help="Skip Wiki write_page")
    ap.add_argument("--doc-id", default="", help="doc_id passed to process_chunks")
    args = ap.parse_args(list(argv) if argv is not None else None)

    if args.all:
        targets = _list_seed_domains()
        if not targets:
            print(f"No seed JSON under {SEED_DIR}", file=sys.stderr)
            return 1
    elif args.domain:
        targets = [args.domain]
    else:
        ap.print_help()
        return 1

    ok = 0
    fail = 0
    for domain_id in targets:
        print(f"==> {domain_id} (in-process) ...", flush=True)
        result = asyncio.run(
            ingest_domain_inprocess(
                domain_id,
                text_file=args.text_file if len(targets) == 1 else "",
                auto_write=not args.no_write,
                collection_id=args.collection,
                doc_id=args.doc_id,
            )
        )
        if result.get("error"):
            fail += 1
            print(f"  FAILED: {result.get('message')}")
        else:
            ok += 1
            print(
                f"  DONE written={result.get('written_count', 0)} "
                f"keys={sorted(k for k in result.keys() if k != 'written_pages')[:8]}"
            )
    print(f"Done: {ok} OK, {fail} FAILED")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
