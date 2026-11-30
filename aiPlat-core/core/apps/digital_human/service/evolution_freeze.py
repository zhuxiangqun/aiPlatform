"""进化冻结窗（EV18）— 禁止新 production_write，允许 rollback。

非目标：不关闭 HUMAN_GATE；不封 D.constitution；不宣称 E5。
状态：~/.aiplat/digital_human/evolution_freeze.json + 审计 jsonl。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.evolution_freeze")


def _state_path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "evolution_freeze.json"


def _audit_path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "evolution_freeze_audit.jsonl"


def _clear_freeze_for_tests() -> None:
    """单测清理冻结状态与审计。"""
    for p in (_state_path(), _audit_path()):
        if p.is_file():
            p.unlink()


def _read_state() -> Dict[str, Any]:
    path = _state_path()
    if not path.is_file():
        return {
            "active": False,
            "reason": "",
            "actor": "",
            "started_at": 0,
            "ends_at": 0,
            "updated_at": 0,
        }
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {
            "active": False,
            "reason": "corrupt_state",
            "actor": "",
            "started_at": 0,
            "ends_at": 0,
            "updated_at": 0,
        }
    if not isinstance(raw, dict):
        return {
            "active": False,
            "reason": "",
            "actor": "",
            "started_at": 0,
            "ends_at": 0,
            "updated_at": 0,
        }
    return {
        "active": bool(raw.get("active")),
        "reason": str(raw.get("reason") or "")[:300],
        "actor": str(raw.get("actor") or "")[:80],
        "started_at": int(raw.get("started_at") or 0),
        "ends_at": int(raw.get("ends_at") or 0),
        "updated_at": int(raw.get("updated_at") or 0),
    }


def _write_state(state: Dict[str, Any]) -> None:
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _append_audit(row: Dict[str, Any]) -> None:
    path = _audit_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def get_evolution_freeze_state(*, now: Optional[int] = None) -> Dict[str, Any]:
    """读取冻结窗状态（过期自动视为 inactive）。

    Args:
        now: 可选时钟（单测）。
    """
    ts = int(now if now is not None else time.time())
    st = _read_state()
    active = bool(st.get("active"))
    ends = int(st.get("ends_at") or 0)
    if active and ends and ts > ends:
        # 过期：落盘关闭并记审计（幂等）
        st["active"] = False
        st["updated_at"] = ts
        st["expired"] = True
        try:
            _write_state(
                {
                    "active": False,
                    "reason": st.get("reason") or "",
                    "actor": "system-expiry",
                    "started_at": int(st.get("started_at") or 0),
                    "ends_at": ends,
                    "updated_at": ts,
                }
            )
            _append_audit(
                {
                    "event": "expire",
                    "at": ts,
                    "actor": "system-expiry",
                    "reason": "ends_at_passed",
                    "previous_reason": st.get("reason") or "",
                }
            )
        except OSError:
            logger.debug("freeze expiry persist failed", exc_info=True)
        active = False
    return {
        "ok": True,
        "active": active,
        "reason": st.get("reason") or "",
        "actor": st.get("actor") or "",
        "started_at": int(st.get("started_at") or 0) or None,
        "ends_at": ends or None,
        "updated_at": int(st.get("updated_at") or 0) or None,
        "e5_claimed": False,
        "code": "evo.freeze_active" if active else "",
    }


def set_evolution_freeze(
    *,
    active: bool,
    actor: str = "platform-oncall",
    reason: str = "",
    duration_sec: int = 0,
    ends_at: int = 0,
) -> Dict[str, Any]:
    """开启或关闭进化冻结窗。

    Args:
        active: True 开启 / False 关闭。
        actor: 操作人。
        reason: 原因（开启时 SHOULD 非空）。
        duration_sec: 相对时长（秒）；与 ends_at 二选一。
        ends_at: 绝对结束 unix 秒；0 表示无自动过期。
    """
    now = int(time.time())
    who = (actor or "platform-oncall").strip()[:80] or "platform-oncall"
    why = (reason or "").strip()[:300]
    # OD4：仅名册 Owner 或 security_veto 可开闭（角色桩；≠ core_ready）
    try:
        from core.apps.digital_human.service.evolution_raci import assert_freeze_operator

        auth = assert_freeze_operator(actor=who)
        if not auth.get("ok"):
            return {
                "ok": False,
                "reason": auth.get("reason") or "freeze_actor_denied",
                "code": auth.get("code") or "evo.freeze_actor_denied",
                "allowed": auth.get("allowed") or [],
                "actor": who,
                "e5_claimed": False,
            }
    except Exception:
        logger.debug("freeze actor check failed", exc_info=True)
        return {
            "ok": False,
            "reason": "freeze_actor_check_error",
            "code": "evo.freeze_actor_denied",
            "actor": who,
            "e5_claimed": False,
        }
    if active and not why:
        return {"ok": False, "reason": "freeze_reason_required", "e5_claimed": False}
    end = int(ends_at or 0)
    if active and not end and duration_sec:
        end = now + max(60, int(duration_sec))
    prev = _read_state()
    state = {
        "active": bool(active),
        "reason": why if active else (why or str(prev.get("reason") or "")),
        "actor": who,
        "started_at": now if active else int(prev.get("started_at") or 0),
        "ends_at": end if active else 0,
        "updated_at": now,
    }
    _write_state(state)
    _append_audit(
        {
            "event": "activate" if active else "deactivate",
            "at": now,
            "actor": who,
            "reason": why,
            "ends_at": state["ends_at"] or None,
            "previous_active": bool(prev.get("active")),
        }
    )
    return {
        "ok": True,
        "active": bool(active),
        "reason": state["reason"],
        "actor": who,
        "started_at": state["started_at"] or None,
        "ends_at": state["ends_at"] or None,
        "updated_at": now,
        "e5_claimed": False,
        "code": "evo.freeze_active" if active else "",
    }


def list_evolution_freeze_audit(*, limit: int = 50) -> List[Dict[str, Any]]:
    """冻结窗审计（新→旧）。

    Args:
        limit: 条数上限。
    """
    path = _audit_path()
    if not path.is_file():
        return []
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
    return rows[: max(1, int(limit))]


def assert_production_write_not_frozen(*, now: Optional[int] = None) -> Dict[str, Any]:
    """生产写前门禁：冻结窗内 → evo.freeze_active（rollback 不走此门）。

    Args:
        now: 可选时钟。
    """
    st = get_evolution_freeze_state(now=now)
    if st.get("active"):
        return {
            "ok": False,
            "code": "evo.freeze_active",
            "reason": st.get("reason") or "freeze_window_active",
            "ends_at": st.get("ends_at"),
        }
    return {"ok": True, "code": "", "reason": ""}
