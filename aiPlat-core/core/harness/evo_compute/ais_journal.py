"""AIS 检测落盘（EV13 可测摘要）— 非生产事件总线。

非目标：不接真实平台事件流；不自动修复；不宣称 G3 完成。
落盘：~/.aiplat/evo_compute/ais_detections.jsonl
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.evo_compute.ais_journal")


def _path() -> Path:
    return Path(get_aiplat_home()) / "evo_compute" / "ais_detections.jsonl"


def _clear_ais_journal_for_tests() -> None:
    """单测清理 AIS 检测台账。"""
    p = _path()
    if p.is_file():
        p.unlink()


def record_ais_detection(result: Dict[str, Any]) -> Dict[str, Any]:
    """将 detect_anomalies 回执摘要写入本地台账。

    Args:
        result: detect_anomalies 返回值。
    """
    if not isinstance(result, dict):
        return {"ok": False, "reason": "result_required"}
    now = int(time.time())
    hits = result.get("hits") if isinstance(result.get("hits"), list) else []
    row = {
        "schema_kind": "ais_detection",
        "at": now,
        "n_events": int(result.get("n_events") or 0),
        "n_hits": int(result.get("n_hits") or len(hits)),
        "n_signatures": int(result.get("n_signatures") or 0),
        "within_false_positive_budget": bool(result.get("within_false_positive_budget")),
        "false_positive_rate": result.get("false_positive_rate"),
        "signatures_fingerprint": str(result.get("signatures_fingerprint") or "")[:32],
        "hit_kinds": sorted(
            {
                str(h.get("kind") or "")
                for h in hits
                if isinstance(h, dict) and h.get("kind")
            }
        ),
        "auto_remediate": False,
        "production_write": False,
        "e5_claimed": False,
        "g3_complete": False,
    }
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as e:
        logger.debug("record_ais_detection failed: %s", e, exc_info=True)
        return {"ok": False, "reason": str(e), "e5_claimed": False}
    return {"ok": True, "path": str(path), "row": row, "e5_claimed": False}


def list_ais_detections(*, limit: int = 50) -> List[Dict[str, Any]]:
    """列出 AIS 检测摘要（新→旧）。

    Args:
        limit: 条数上限。
    """
    path = _path()
    if not path.is_file():
        return []
    lim = max(1, min(500, int(limit)))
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
            if isinstance(obj, dict):
                rows.append(obj)
    except OSError:
        return []
    rows.reverse()
    return rows[:lim]


def ais_ops_summary(*, limit: int = 20) -> Dict[str, Any]:
    """运营摘要。

    Args:
        limit: 扫描上限。
    """
    rows = list_ais_detections(limit=limit)
    latest = rows[0] if rows else None
    return {
        "ok": True,
        "count": len(rows),
        "latest": latest,
        "auto_remediate": False,
        "production_write": False,
        "e5_claimed": False,
        "note": "local detect journal only; ≠ production event bus",
    }
