"""小朱命令频控：落盘滑动窗口 + 文件锁。

职责：按 tenant+command 计数；同 idempotency_key 不计第二次；denied 不计。
非目标：跨机器强一致（多进程本机文件锁即可）。
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, Set

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.consultant_command_rate_limit")

_WINDOW_SEC = 3600


def _path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "command_rate_limits.jsonl"


def _lock_path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "command_rate_limits.lock"


def check_and_record(
    *,
    tenant_id: str,
    command_id: str,
    limit_per_hour: int,
    idempotency_key: str = "",
) -> Dict[str, Any]:
    """鉴权通过后、进入 handler 前调用。超限返回 allowed=False。

    Args:
        tenant_id: 租户。
        command_id: 命令 id。
        limit_per_hour: 每小时上限。
        idempotency_key: 幂等键；重复不计次。
    """
    if limit_per_hour <= 0:
        return {"allowed": True, "count": 0, "limit": limit_per_hour}
    tid = (tenant_id or "default").strip() or "default"
    cid = (command_id or "").strip()
    ikey = (idempotency_key or "").strip()
    now = time.time()
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = _lock_path()
    lock.parent.mkdir(parents=True, exist_ok=True)

    # 简易文件锁（fcntl 在部分环境不可用时退化为 open exclusive）
    fd = None
    try:
        fd = os.open(str(lock), os.O_CREAT | os.O_RDWR)
        try:
            import fcntl

            fcntl.flock(fd, fcntl.LOCK_EX)
        except Exception:
            # 无 fcntl 时仍写台账：频控失败不能变成「命令直接拒绝」。
            logger.debug("command rate-limit flock unavailable", exc_info=True)

        rows: list = []
        seen_keys: Set[str] = set()
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                ts = float(row.get("ts") or 0)
                if now - ts > _WINDOW_SEC:
                    continue
                rows.append(row)
                k = str(row.get("idempotency_key") or "")
                if k:
                    seen_keys.add(k)

        if ikey and ikey in seen_keys:
            return {"allowed": True, "count": _count(rows, tid, cid), "limit": limit_per_hour, "idempotent_skip": True}

        count = _count(rows, tid, cid)
        if count >= int(limit_per_hour):
            return {"allowed": False, "count": count, "limit": limit_per_hour, "result_code": "denied"}

        rows.append(
            {
                "ts": now,
                "tenant_id": tid,
                "command_id": cid,
                "idempotency_key": ikey,
            }
        )
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            for r in rows[-5000:]:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        tmp.replace(path)
        return {"allowed": True, "count": count + 1, "limit": limit_per_hour}
    finally:
        if fd is not None:
            try:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_UN)
            except Exception:
                logger.debug("command rate-limit unlock failed", exc_info=True)
            try:
                os.close(fd)
            except Exception:
                logger.debug("command rate-limit lock fd close failed", exc_info=True)


def _count(rows: list, tenant_id: str, command_id: str) -> int:
    n = 0
    for r in rows:
        if str(r.get("tenant_id")) == tenant_id and str(r.get("command_id")) == command_id:
            n += 1
    return n
