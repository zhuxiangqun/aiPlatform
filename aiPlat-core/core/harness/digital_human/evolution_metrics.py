"""自进化目标测量历史（曲线数据源）。

非目标：不造假历史点；不宣称 E5；刷页面时按 goal_id 节流写入。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.evolution_metrics")

# 同一 goal_id 最短写入间隔（秒）
DEFAULT_MIN_INTERVAL_SEC = 300


def _metrics_path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "goal_metrics.jsonl"


def _clear_metrics_for_tests() -> None:
    """测试用：清空指标历史文件。"""
    path = _metrics_path()
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        logger.debug("clear metrics failed", exc_info=True)


def _last_ts_for_goal(goal_id: str, path: Path) -> int:
    """读取文件中该 goal 最近一条 ts（扫尾部，避免全量加载）。"""
    if not path.is_file():
        return 0
    last = 0
    try:
        # 只看末尾 ~64KB，够覆盖近期多域写入
        with path.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 65536))
            chunk = f.read().decode("utf-8", errors="ignore")
        for line in chunk.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, dict):
                continue
            if str(row.get("goal_id") or "") != goal_id:
                continue
            last = max(last, int(row.get("ts") or 0))
    except OSError:
        logger.debug("read last ts failed", exc_info=True)
    return last


def append_goal_metrics(
    rows: List[Dict[str, Any]],
    *,
    min_interval_sec: int = DEFAULT_MIN_INTERVAL_SEC,
    now: Optional[int] = None,
) -> Dict[str, Any]:
    """追加目标测量点；按 goal_id 节流。

    Args:
        rows: 测量行（需含 goal_id；可选 value/meets/baseline_missing/ts）。
        min_interval_sec: 同一 goal 最短间隔秒数。
        now: 可选固定时间戳（测试）。

    Returns:
        ``{ok, written, skipped}``。
    """
    ts = int(now if now is not None else time.time())
    path = _metrics_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    skipped = 0
    interval = max(0, int(min_interval_sec))
    last_seen: Dict[str, int] = {}
    try:
        with path.open("a", encoding="utf-8") as f:
            for raw in rows or []:
                if not isinstance(raw, dict):
                    skipped += 1
                    continue
                gid = str(raw.get("goal_id") or "").strip()
                if not gid:
                    skipped += 1
                    continue
                if gid not in last_seen:
                    last_seen[gid] = _last_ts_for_goal(gid, path)
                last = int(last_seen.get(gid) or 0)
                if interval > 0 and last and (ts - last) < interval:
                    skipped += 1
                    continue
                point = {
                    "ts": int(raw.get("ts") or ts),
                    "goal_id": gid,
                    "value": raw.get("value"),
                    "meets": raw.get("meets"),
                    "baseline_missing": bool(raw.get("baseline_missing")),
                }
                f.write(json.dumps(point, ensure_ascii=False) + "\n")
                last_seen[gid] = int(point["ts"])
                written += 1
            f.flush()
    except OSError as e:
        logger.debug("append_goal_metrics failed: %s", e, exc_info=True)
        return {"ok": False, "reason": str(e), "written": written, "skipped": skipped}
    return {"ok": True, "written": written, "skipped": skipped}


def load_goal_series(goal_id: str, *, limit: int = 200) -> List[Dict[str, Any]]:
    """加载单域时间序列（按 ts 升序）。

    Args:
        goal_id: 目标 id。
        limit: 最多返回点数。
    """
    gid = (goal_id or "").strip()
    if not gid:
        return []
    path = _metrics_path()
    if not path.is_file():
        return []
    lim = max(1, min(2000, int(limit)))
    out: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, dict):
                continue
            if str(row.get("goal_id") or "") != gid:
                continue
            out.append(
                {
                    "ts": int(row.get("ts") or 0),
                    "value": row.get("value"),
                    "meets": row.get("meets"),
                    "baseline_missing": bool(row.get("baseline_missing")),
                }
            )
    except OSError:
        logger.debug("load_goal_series failed", exc_info=True)
        return []
    out.sort(key=lambda r: int(r.get("ts") or 0))
    if len(out) > lim:
        out = out[-lim:]
    return out


def load_all_series(*, limit_per_goal: int = 200) -> Dict[str, List[Dict[str, Any]]]:
    """加载全部 goal 的时间序列。

    Args:
        limit_per_goal: 每域最多点数。
    """
    path = _metrics_path()
    if not path.is_file():
        return {}
    buckets: Dict[str, List[Dict[str, Any]]] = {}
    lim = max(1, min(2000, int(limit_per_goal)))
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, dict):
                continue
            gid = str(row.get("goal_id") or "").strip()
            if not gid:
                continue
            buckets.setdefault(gid, []).append(
                {
                    "ts": int(row.get("ts") or 0),
                    "value": row.get("value"),
                    "meets": row.get("meets"),
                    "baseline_missing": bool(row.get("baseline_missing")),
                }
            )
    except OSError:
        logger.debug("load_all_series failed", exc_info=True)
        return {}
    out: Dict[str, List[Dict[str, Any]]] = {}
    for gid, pts in buckets.items():
        pts.sort(key=lambda r: int(r.get("ts") or 0))
        out[gid] = pts[-lim:] if len(pts) > lim else pts
    return out
