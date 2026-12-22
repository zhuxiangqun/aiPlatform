#!/usr/bin/env python3
"""
Ingest seed data into ontology engine via HTTP — Phase B2.

Usage:
  python scripts/ingest_seed.py --domain supply-chain
  python scripts/ingest_seed.py --all
  python scripts/ingest_seed.py --domain supply-chain --base-url http://localhost:8000

Requires: server running on base_url/api/core.
Seed data must be generated first: python scripts/seed_wiki.py --all

``POST …/engine/process-and-write`` 只吃 ``text``（引擎 chunks），
不认 entities/relations 直插。本脚本把 seed JSON 合成 text 再 POST。

无服务器时用 in-process 全量引擎：
  PYTHONPATH=aiPlat-core python3 scripts/ingest_seed_inprocess.py --domain <id>
直写 Graph/Wiki（不经引擎）见 ``scripts/quick_seed.py``。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List

SEED_DIR = os.path.expanduser("~/.aiplat/seed_data")
API_PREFIX = "/api/core"


def post_json(url: str, data: dict, timeout: int = 60) -> dict:
    """POST JSON and return parsed response.

    Args:
        url: 目标 URL。
        data: JSON 体。
        timeout: 超时秒数。
    """
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:500]
        return {"error": True, "status": e.code, "body": body}
    except Exception as e:
        return {"error": True, "message": str(e)}


def entities_to_text(domain_id: str, data: Dict[str, Any]) -> str:
    """将 seed JSON 的 entities/relations 合成引擎可读 text。

    Args:
        domain_id: 域 ID。
        data: seed JSON dict。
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


def ingest_domain(base_url: str, domain_id: str) -> bool:
    """Ingest seed data for one domain via process-and-write API.

    Args:
        base_url: 服务根 URL。
        domain_id: domain 标识。
    """
    seed_path = os.path.join(SEED_DIR, f"{domain_id}.json")
    if not os.path.isfile(seed_path):
        print(f"  ⚠ No seed file for '{domain_id}', skipping")
        return False

    with open(seed_path, encoding="utf-8") as f:
        data = json.load(f)

    entities = data.get("entities", [])
    relations = data.get("relations", [])
    text = entities_to_text(domain_id, data if isinstance(data, dict) else {})
    print(
        f"  {domain_id}: {len(entities)} entities, {len(relations)} relations "
        f"→ text_chars={len(text)}"
    )

    url = f"{base_url}{API_PREFIX}/ontology/engine/process-and-write"
    payload = {
        "domain_id": domain_id,
        "text": text,
        "doc_id": f"seed-{domain_id}",
        "collection_id": domain_id,
        "auto_write": True,
    }

    print(f"    POST {url} ... ", end="", flush=True)
    start = time.time()
    result = post_json(url, payload, timeout=120)
    elapsed = time.time() - start

    if result.get("error"):
        print(
            f"FAILED ({elapsed:.1f}s): "
            f"{result.get('status', '?')} "
            f"{result.get('message', result.get('body', '')[:100])}"
        )
        return False
    status = result.get("status", "ok")
    entities_processed = result.get(
        "entities_processed", result.get("entity_count", "?")
    )
    written = result.get("written_count", result.get("written_pages"))
    print(
        f"DONE ({elapsed:.1f}s): status={status}, "
        f"entities={entities_processed}, written={written}"
    )
    return True


def verify_domain(base_url: str, domain_id: str) -> bool:
    """Verify seed data landed in GraphIndex.

    Args:
        base_url: 服务根 URL。
        domain_id: domain 标识。
    """
    url = f"{base_url}{API_PREFIX}/ontology/engine/graph-stats/{domain_id}"
    try:
        result = post_json(url, {}, timeout=10)
        if result.get("error"):
            print("    Verify: API returned error")
            return False
        node_count = result.get("entity_count", result.get("node_count", "?"))
        edge_count = result.get("edge_count", result.get("relation_count", "?"))
        print(f"    GraphIndex: {node_count} entities, {edge_count} edges")
        return True
    except Exception as e:
        print(f"    Verify: {e}")
        return False


def main() -> None:
    """CLI 入口。"""
    parser = argparse.ArgumentParser(
        description="Ingest domain seed data into ontology engine (HTTP)"
    )
    parser.add_argument("--domain", help="Single domain ID")
    parser.add_argument(
        "--all", action="store_true", help="Ingest all domains with seed data"
    )
    parser.add_argument(
        "--base-url", default="http://localhost:8000", help="Server base URL"
    )
    parser.add_argument(
        "--skip-verify", action="store_true", help="Skip post-ingest verification"
    )
    args = parser.parse_args()

    if args.all:
        targets = []
        if os.path.isdir(SEED_DIR):
            for f in sorted(os.listdir(SEED_DIR)):
                if f.endswith(".json"):
                    targets.append(f[:-5])
    elif args.domain:
        targets = [args.domain]
    else:
        parser.print_help()
        sys.exit(1)

    print(f"Ingesting {len(targets)} domain(s) to {args.base_url}{API_PREFIX}\n")
    ok = 0
    fail = 0
    for domain_id in targets:
        if ingest_domain(args.base_url, domain_id):
            ok += 1
            if not args.skip_verify:
                verify_domain(args.base_url, domain_id)
        else:
            fail += 1
        print()

    print(f"Done: {ok} OK, {fail} FAILED")
    sys.exit(0 if fail == 0 else 1)


if __name__ == "__main__":
    main()
