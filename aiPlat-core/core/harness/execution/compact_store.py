"""compact_store — CCR 外置原文的生命周期（TTL / 字节预算 / LRU）。

职责：为 ``traceable_compact.store_compact_blob`` 提供可淘汰存储策略，
避免 compact_store 只写不删撑爆磁盘。
非目标：替代 content-addressed 去重；不跨进程分布式锁。

策略（可 env 覆盖）：
  - AIPLAT_COMPACT_TTL_SECONDS（默认 604800=7d；0=禁用 TTL）
  - AIPLAT_COMPACT_STORE_MAX_MB（默认 256；0=禁用字节帽）
  - AIPLAT_COMPACT_STORE_MAX_ENTRIES（默认 1000；0=禁用条数帽）

读序：write_blob_meta → touch_blob_access → maybe_evict_compact_store。
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_log = logging.getLogger("aiplat.compact_store")

DEFAULT_TTL_SECONDS = 7 * 24 * 3600
DEFAULT_MAX_MB = 256
DEFAULT_MAX_ENTRIES = 1000


def _env_int(name: str, default: int) -> int:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def compact_store_limits() -> Dict[str, int]:
    """当前淘汰限额快照。

    Returns:
        ttl_seconds / max_bytes / max_entries。
    """
    ttl = _env_int("AIPLAT_COMPACT_TTL_SECONDS", DEFAULT_TTL_SECONDS)
    max_mb = _env_int("AIPLAT_COMPACT_STORE_MAX_MB", DEFAULT_MAX_MB)
    max_entries = _env_int("AIPLAT_COMPACT_STORE_MAX_ENTRIES", DEFAULT_MAX_ENTRIES)
    return {
        "ttl_seconds": max(0, ttl),
        "max_bytes": max(0, max_mb) * 1024 * 1024,
        "max_entries": max(0, max_entries),
    }


def write_blob_meta(
    store_dir: Path,
    digest: str,
    *,
    session_id: str = "",
    size_bytes: int = 0,
) -> None:
    """写入/刷新 sidecar 元数据（创建时间 + 最近访问 + 大小）。

    Args:
        store_dir: compact_store 目录。
        digest: content hash。
        session_id: 可选会话标签。
        size_bytes: 原文字节数。
    """
    now = time.time()
    meta_path = store_dir / f"{digest}.meta"
    created = now
    if meta_path.is_file():
        prev = _parse_meta(meta_path)
        if prev.get("created_at"):
            try:
                created = float(prev["created_at"])
            except (TypeError, ValueError):
                created = now
    lines = [
        f"created_at={created:.6f}",
        f"last_access={now:.6f}",
        f"size_bytes={int(size_bytes or 0)}",
    ]
    if session_id:
        lines.append(f"session_id={session_id}")
    try:
        meta_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        _log.debug("write_blob_meta failed for %s", digest[:16], exc_info=True)


def touch_blob_access(store_dir: Path, digest: str) -> None:
    """取回成功时刷新 last_access（LRU 依据）。

    Args:
        store_dir: compact_store 目录。
        digest: content hash。
    """
    meta_path = store_dir / f"{digest}.meta"
    txt_path = store_dir / f"{digest}.txt"
    if not txt_path.is_file():
        return
    size = 0
    try:
        size = txt_path.stat().st_size
    except OSError:
        size = 0
    session_id = ""
    created = time.time()
    if meta_path.is_file():
        prev = _parse_meta(meta_path)
        session_id = str(prev.get("session_id") or "")
        try:
            created = float(prev.get("created_at") or created)
        except (TypeError, ValueError):
            # 为什么：meta 损坏时保留默认 created，不阻断 touch/淘汰
            _log.debug("touch_blob_access: bad created_at for %s", digest[:16], exc_info=True)
    now = time.time()
    lines = [
        f"created_at={created:.6f}",
        f"last_access={now:.6f}",
        f"size_bytes={int(size)}",
    ]
    if session_id:
        lines.append(f"session_id={session_id}")
    try:
        meta_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        _log.debug("touch_blob_access failed for %s", digest[:16], exc_info=True)


def maybe_evict_compact_store(store_dir: Path) -> Dict[str, Any]:
    """按 TTL → 条数帽 → 字节帽淘汰最旧（LRU）条目。

    Args:
        store_dir: compact_store 目录。

    Returns:
        removed / kept / bytes / reasons 观测字典。
    """
    limits = compact_store_limits()
    entries = _list_entries(store_dir)
    removed: List[str] = []
    reasons: Dict[str, int] = {"ttl": 0, "max_entries": 0, "max_bytes": 0}
    now = time.time()
    ttl = limits["ttl_seconds"]

    # 1) TTL
    survivors: List[Dict[str, Any]] = []
    for e in entries:
        if ttl > 0 and (now - float(e["last_access"])) > ttl:
            if _delete_entry(store_dir, e["digest"]):
                removed.append(e["digest"][:16])
                reasons["ttl"] += 1
            continue
        survivors.append(e)

    # LRU 排序：最久未访问优先删
    survivors.sort(key=lambda x: float(x["last_access"]))

    # 2) 条数帽
    max_entries = limits["max_entries"]
    if max_entries > 0:
        while len(survivors) > max_entries:
            victim = survivors.pop(0)
            if _delete_entry(store_dir, victim["digest"]):
                removed.append(victim["digest"][:16])
                reasons["max_entries"] += 1

    # 3) 字节帽
    max_bytes = limits["max_bytes"]
    if max_bytes > 0:
        total = sum(int(e["size_bytes"]) for e in survivors)
        while survivors and total > max_bytes:
            victim = survivors.pop(0)
            total -= int(victim["size_bytes"])
            if _delete_entry(store_dir, victim["digest"]):
                removed.append(victim["digest"][:16])
                reasons["max_bytes"] += 1

    kept_bytes = sum(int(e["size_bytes"]) for e in survivors)
    stats = {
        "removed": len(removed),
        "kept": len(survivors),
        "bytes": kept_bytes,
        "reasons": reasons,
        "limits": limits,
    }
    if removed:
        _log.info(
            "compact_store evicted=%s kept=%s bytes=%s reasons=%s",
            len(removed),
            len(survivors),
            kept_bytes,
            reasons,
        )
    return stats


def _parse_meta(path: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    except OSError:
        # 为什么：meta 读失败时按空 dict 降级，淘汰仍可依 mtime
        _log.debug("parse compact meta failed: %s", path, exc_info=True)
    return out


def _list_entries(store_dir: Path) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    if not store_dir.is_dir():
        return entries
    for txt in store_dir.glob("*.txt"):
        digest = txt.stem
        if not digest:
            continue
        try:
            st = txt.stat()
            size = int(st.st_size)
            mtime = float(st.st_mtime)
        except OSError:
            continue
        meta = _parse_meta(store_dir / f"{digest}.meta")
        try:
            created = float(meta.get("created_at") or mtime)
        except (TypeError, ValueError):
            created = mtime
        try:
            last_access = float(meta.get("last_access") or mtime)
        except (TypeError, ValueError):
            last_access = mtime
        try:
            meta_size = int(meta.get("size_bytes") or 0)
        except (TypeError, ValueError):
            meta_size = 0
        entries.append(
            {
                "digest": digest,
                "size_bytes": meta_size or size,
                "created_at": created,
                "last_access": last_access,
            }
        )
    return entries


def _delete_entry(store_dir: Path, digest: str) -> bool:
    ok = False
    for suffix in (".txt", ".meta"):
        path = store_dir / f"{digest}{suffix}"
        try:
            if path.is_file():
                path.unlink()
                ok = True
        except OSError:
            _log.debug("delete compact entry failed: %s", path.name, exc_info=True)
    return ok
