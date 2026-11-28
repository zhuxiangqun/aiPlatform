"""候选血缘台账（EV06 最小可测面）— jsonl 边记录。

非目标：不替代评测血缘产品；不写生产路由；不宣称 lineage 产品化。
落盘：~/.aiplat/evo_compute/lineage.jsonl
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.evo_compute.lineage_store")


def _path() -> Path:
    return Path(get_aiplat_home()) / "evo_compute" / "lineage.jsonl"


def _clear_lineage_for_tests() -> None:
    """单测清理血缘台账。"""
    p = _path()
    if p.is_file():
        p.unlink()


def append_lineage_edges(
    *,
    genome_id: str,
    candidates: Sequence[Dict[str, Any]],
    algorithm: str = "",
    experiment_id: str = "",
) -> Dict[str, Any]:
    """批量追加候选→父代边。

    Args:
        genome_id: Genome id。
        candidates: 含 candidate_id / parent_ids 的候选列表。
        algorithm: 算法标记（ga/de/pso…）。
        experiment_id: 可选实验绑定。
    """
    gid = (genome_id or "").strip()
    if not gid:
        return {"ok": False, "reason": "genome_id_required", "written": 0}
    now = int(time.time())
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    try:
        with path.open("a", encoding="utf-8") as fh:
            for c in candidates or []:
                if not isinstance(c, dict):
                    continue
                cid = str(c.get("candidate_id") or "").strip()
                if not cid:
                    continue
                parents = c.get("parent_ids") if isinstance(c.get("parent_ids"), list) else []
                row = {
                    "schema_kind": "evo_lineage_edge",
                    "at": now,
                    "genome_id": gid,
                    "candidate_id": cid,
                    "parent_ids": [str(p) for p in parents if str(p).strip()],
                    "algorithm": (algorithm or str(c.get("algorithm") or ""))[:40],
                    "experiment_id": (experiment_id or "")[:80],
                    "generation": int(c.get("generation") or 0),
                    "fingerprint": str(c.get("fingerprint") or "")[:64],
                    "e5_claimed": False,
                    "production_write": False,
                }
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                written += 1
    except OSError as e:
        logger.debug("append_lineage_edges failed: %s", e, exc_info=True)
        return {"ok": False, "reason": str(e), "written": written}
    return {
        "ok": True,
        "written": written,
        "path": str(path),
        "e5_claimed": False,
        "production_write": False,
    }


def list_lineage(
    *,
    genome_id: str = "",
    candidate_id: str = "",
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """列出血缘边（新→旧）。

    Args:
        genome_id: 可选过滤。
        candidate_id: 可选过滤。
        limit: 条数上限。
    """
    path = _path()
    if not path.is_file():
        return []
    gid = (genome_id or "").strip()
    cid = (candidate_id or "").strip()
    lim = max(1, min(2000, int(limit)))
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            if gid and str(obj.get("genome_id") or "") != gid:
                continue
            if cid and str(obj.get("candidate_id") or "") != cid:
                continue
            rows.append(obj)
    except OSError:
        return []
    rows.reverse()
    return rows[:lim]


def lineage_ops_summary(*, limit: int = 20) -> Dict[str, Any]:
    """运营摘要：最近边数 / 最新一条。

    Args:
        limit: 扫描上限。
    """
    rows = list_lineage(limit=limit)
    latest = rows[0] if rows else None
    return {
        "ok": True,
        "count": len(rows),
        "latest": latest,
        "e5_claimed": False,
        "note": "EV06 lineage jsonl slice; not a full lineage product",
    }
