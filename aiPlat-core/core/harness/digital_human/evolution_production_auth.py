"""生产写授权台账（EV12 / Neg-PW）。

非目标：不自动授权；不宣称 production 已开通；不关闭 HUMAN_GATE。
存储：~/.aiplat/digital_human/evolution_production_auth.jsonl
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.evolution_production_auth")


def _store_path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "evolution_production_auth.jsonl"


def _clear_auth_for_tests() -> None:
    """单测清理授权台账。"""
    path = _store_path()
    if path.is_file():
        path.unlink()


def _append(row: Dict[str, Any]) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def list_production_write_auths(*, limit: int = 50) -> List[Dict[str, Any]]:
    """列出授权记录（新→旧）。

    Args:
        limit: 条数上限。
    """
    path = _store_path()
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
            if isinstance(obj, dict) and obj.get("schema_kind") == "production_write_auth":
                rows.append(obj)
    except OSError:
        return []
    rows.reverse()
    return rows[: max(1, int(limit))]


def get_production_write_auth(auth_id: str) -> Optional[Dict[str, Any]]:
    """按 id 取授权。

    Args:
        auth_id: 授权 id。
    """
    aid = (auth_id or "").strip()
    if not aid:
        return None
    for row in list_production_write_auths(limit=500):
        if str(row.get("auth_id") or "") == aid:
            return row
    return None


def issue_production_write_auth(
    *,
    actor: str,
    scope: str,
    candidate_id: str = "",
    skill_name: str = "",
    genome_id: str = "",
    reason: str = "",
    expires_at: int = 0,
    ttl_sec: int = 3600,
    security_veto_actor: str = "",
) -> Dict[str, Any]:
    """签发短时 production_write 授权（须人批后由安全/值班签发）。

    Args:
        actor: 签发人（建议 ≠ Genome Owner）。
        scope: 范围标签（如 canary_global_router）。
        candidate_id: 候选 id。
        skill_name: Skill 名。
        genome_id: Genome id。
        reason: 原因。
        expires_at: 绝对过期；0 则用 ttl_sec。
        ttl_sec: 相对时效（默认 1h）。
        security_veto_actor: 记录安全会签人（可空）。
    """
    who = (actor or "").strip()
    if not who:
        return {"ok": False, "reason": "actor_required", "e5_claimed": False}
    sc = (scope or "").strip()
    if not sc:
        return {"ok": False, "reason": "scope_required", "e5_claimed": False}
    why = (reason or "").strip()
    if not why:
        return {"ok": False, "reason": "reason_required", "e5_claimed": False}
    now = int(time.time())
    exp = int(expires_at or 0) or (now + max(60, int(ttl_sec or 3600)))
    auth_id = f"pwauth_{uuid.uuid4().hex[:12]}"
    row: Dict[str, Any] = {
        "schema_kind": "production_write_auth",
        "auth_id": auth_id,
        "status": "active",
        "actor": who[:80],
        "scope": sc[:120],
        "candidate_id": (candidate_id or "").strip()[:80],
        "skill_name": (skill_name or "").strip()[:120],
        "genome_id": (genome_id or "").strip()[:120],
        "reason": why[:300],
        "issued_at": now,
        "expires_at": exp,
        "security_veto_actor": (security_veto_actor or "").strip()[:80],
        "revoked_at": 0,
        "e5_claimed": False,
        "production_write": False,  # 授权本身不是写生产；使用时才写
        "honesty_locks": {
            "e5_claimed": False,
            "certified": False,
            "production_write": False,
            "feeds_production_routing": False,
            "claim_eligible": False,
        },
    }
    _append(row)
    return {"ok": True, "auth": row, "e5_claimed": False}


def revoke_production_write_auth(
    *,
    auth_id: str,
    actor: str = "security-oncall",
    reason: str = "",
) -> Dict[str, Any]:
    """撤销授权（追加 revoked 行）。

    Args:
        auth_id: 授权 id。
        actor: 操作人。
        reason: 原因。
    """
    aid = (auth_id or "").strip()
    prev = get_production_write_auth(aid)
    if not prev:
        return {"ok": False, "reason": "not_found", "auth_id": aid}
    now = int(time.time())
    row = dict(prev)
    row["status"] = "revoked"
    row["revoked_at"] = now
    row["revoked_by"] = (actor or "").strip()[:80]
    row["revoke_reason"] = (reason or "").strip()[:300]
    row["event"] = "revoke"
    _append(row)
    return {"ok": True, "auth": row, "e5_claimed": False}


def assert_production_write_authorized(
    *,
    auth_id: str = "",
    scope: str = "canary_global_router",
    candidate_id: str = "",
    skill_name: str = "",
    now: Optional[int] = None,
) -> Dict[str, Any]:
    """Neg-PW：无有效授权 → evo.production_write_denied。

    Args:
        auth_id: 授权 id（MUST）。
        scope: 期望范围。
        candidate_id: 可选绑定校验。
        skill_name: 可选绑定校验。
        now: 可选时钟。
    """
    aid = (auth_id or "").strip()
    if not aid:
        return {
            "ok": False,
            "code": "evo.production_write_denied",
            "reason": "auth_id_required",
        }
    auth = get_production_write_auth(aid)
    if not auth:
        return {
            "ok": False,
            "code": "evo.production_write_denied",
            "reason": "auth_not_found",
            "auth_id": aid,
        }
    # 取最新状态：同 id 可能有 revoke 追加行，list 已新→旧，get 取首个匹配
    # 若首个是 revoke 则 denied
    if str(auth.get("status") or "") != "active":
        return {
            "ok": False,
            "code": "evo.production_write_denied",
            "reason": f"auth_status={auth.get('status')}",
            "auth_id": aid,
        }
    ts = int(now if now is not None else time.time())
    exp = int(auth.get("expires_at") or 0)
    if exp and ts > exp:
        return {
            "ok": False,
            "code": "evo.production_write_denied",
            "reason": "auth_expired",
            "auth_id": aid,
            "expires_at": exp,
        }
    sc = str(auth.get("scope") or "")
    want = (scope or "").strip()
    if want and sc and sc != want:
        return {
            "ok": False,
            "code": "evo.production_write_denied",
            "reason": f"scope_mismatch:{sc}!={want}",
            "auth_id": aid,
        }
    cid = (candidate_id or "").strip()
    if cid and auth.get("candidate_id") and str(auth.get("candidate_id")) != cid:
        return {
            "ok": False,
            "code": "evo.production_write_denied",
            "reason": "candidate_mismatch",
            "auth_id": aid,
        }
    sk = (skill_name or "").strip()
    if sk and auth.get("skill_name") and str(auth.get("skill_name")) != sk:
        return {
            "ok": False,
            "code": "evo.production_write_denied",
            "reason": "skill_mismatch",
            "auth_id": aid,
        }
    return {
        "ok": True,
        "auth_id": aid,
        "scope": sc,
        "expires_at": exp,
        "actor": auth.get("actor"),
    }
