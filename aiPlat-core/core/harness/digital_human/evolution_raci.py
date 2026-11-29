"""进化 RACI 名册加载与 Owner≠Approver 校验（L.5 / core_ready 前置）。

非目标：不代替组织人事系统；名册未签字不得宣称 core_ready。
默认名册：reports/products/evolution-system/v1.0/raci-roster.yaml
覆盖：AIPLAT_EVO_RACI_ROSTER 路径。
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("aiplat.digital_human.evolution_raci")

# evolution_raci.py → digital_human → harness → core → aiPlat-core → workspace
_REPO_DEFAULT = (
    Path(__file__).resolve().parents[4]
    / "reports"
    / "products"
    / "evolution-system"
    / "v1.0"
    / "raci-roster.yaml"
)


def _roster_path() -> Path:
    env = str(os.environ.get("AIPLAT_EVO_RACI_ROSTER") or "").strip()
    if env:
        return Path(env)
    return _REPO_DEFAULT


def load_raci_roster() -> Dict[str, Any]:
    """加载 RACI 名册 YAML。

    Returns:
        含 entries/signoff；文件缺失时 ok=False。
    """
    path = _roster_path()
    if not path.is_file():
        return {
            "ok": False,
            "reason": "roster_missing",
            "path": str(path),
            "entries": [],
            "signoff": {"filled": False, "blocker": "roster_missing"},
            "core_ready_eligible": False,
        }
    try:
        import yaml

        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as e:
        return {
            "ok": False,
            "reason": f"roster_parse_error:{e}",
            "path": str(path),
            "entries": [],
            "signoff": {"filled": False, "blocker": "parse_error"},
            "core_ready_eligible": False,
        }
    if not isinstance(raw, dict):
        return {
            "ok": False,
            "reason": "roster_invalid",
            "path": str(path),
            "entries": [],
            "signoff": {"filled": False},
            "core_ready_eligible": False,
        }
    entries = raw.get("entries") if isinstance(raw.get("entries"), list) else []
    signoff = raw.get("signoff") if isinstance(raw.get("signoff"), dict) else {}
    filled = bool(signoff.get("filled"))
    gaps: List[str] = []
    for e in entries:
        if not isinstance(e, dict):
            continue
        if not str(e.get("approver") or "").strip():
            gaps.append(str(e.get("genome_id") or e.get("domain_id") or "?"))
        owner = str(e.get("owner") or "").strip().lower()
        approver = str(e.get("approver") or "").strip().lower()
        if owner and approver and owner == approver:
            gaps.append(f"same:{e.get('genome_id')}")
    eligible = filled and not gaps and bool(entries)
    return {
        "ok": True,
        "path": str(path),
        "entries": entries,
        "signoff": signoff,
        "approver_gaps": gaps,
        "core_ready_eligible": eligible,
        "note": "draft roster; filled=false blocks core_ready claim",
    }


def lookup_raci_entry(
    *,
    genome_id: str = "",
    domain_id: str = "",
) -> Optional[Dict[str, Any]]:
    """按 genome / domain 查找名册行。

    Args:
        genome_id: Genome id。
        domain_id: 域 id。
    """
    roster = load_raci_roster()
    gid = (genome_id or "").strip()
    did = (domain_id or "").strip()
    for e in roster.get("entries") or []:
        if not isinstance(e, dict):
            continue
        if gid and str(e.get("genome_id") or "") == gid:
            return e
    for e in roster.get("entries") or []:
        if not isinstance(e, dict):
            continue
        if did and str(e.get("domain_id") or "") == did and not str(e.get("genome_id") or ""):
            return e
    return None


def list_freeze_authorized_actors() -> Dict[str, Any]:
    """OD4：冻结窗允许的操作人集合（名册 Owner ∪ security_veto）。

    Returns:
        actors 去重列表；roster 缺失时 ok=False 且 actors 空。
    """
    roster = load_raci_roster()
    actors: List[str] = []
    seen = set()
    for e in roster.get("entries") or []:
        if not isinstance(e, dict):
            continue
        for key in ("owner", "security_veto"):
            name = str(e.get(key) or "").strip()
            if not name:
                continue
            low = name.lower()
            if low in seen:
                continue
            seen.add(low)
            actors.append(name)
    return {
        "ok": bool(roster.get("ok")),
        "actors": actors,
        "policy": "security_or_owner",
        "note": "OD4 default: Security veto ∪ Domain/Genome Owner may toggle freeze",
        "path": roster.get("path") or "",
    }


def assert_freeze_operator(*, actor: str) -> Dict[str, Any]:
    """OD4：冻结窗开闭须由 Owner 或 security_veto 操作（角色桩即可）。

    Args:
        actor: 操作人（角色名或真人名，与名册字符串对齐）。

    Returns:
        ok=False 且 code=evo.freeze_actor_denied 时拒绝变更。
    """
    who = (actor or "").strip()
    if not who:
        return {
            "ok": False,
            "code": "evo.freeze_actor_denied",
            "reason": "actor_required",
            "actor": who,
        }
    # 紧急旁路：仅运维显式开启；不得默认打开
    bypass = str(os.environ.get("AIPLAT_EVO_FREEZE_SKIP_RACI") or "").strip().lower()
    if bypass in ("1", "true", "yes", "on"):
        return {
            "ok": True,
            "waived": True,
            "code": "",
            "reason": "AIPLAT_EVO_FREEZE_SKIP_RACI",
            "actor": who,
        }
    allowed = list_freeze_authorized_actors()
    names = allowed.get("actors") or []
    if not names:
        # 名册不可用：不静默放行（避免任意人开关冻结）
        return {
            "ok": False,
            "code": "evo.freeze_actor_denied",
            "reason": "roster_actors_empty",
            "actor": who,
            "allowed": [],
        }
    if who.lower() in {str(a).lower() for a in names}:
        return {
            "ok": True,
            "code": "",
            "reason": "",
            "actor": who,
            "allowed": names,
            "policy": "security_or_owner",
        }
    return {
        "ok": False,
        "code": "evo.freeze_actor_denied",
        "reason": "actor_not_owner_or_security",
        "actor": who,
        "allowed": names,
        "policy": "security_or_owner",
    }


def assert_approver_separation(
    *,
    actor: str,
    genome_id: str = "",
    domain_id: str = "",
    conflict_waiver: bool = False,
    require_named_approver: bool = False,
) -> Dict[str, Any]:
    """Owner ≠ 唯一 Approver；无豁免时 actor 不得等于 Owner。

    Args:
        actor: 决策人。
        genome_id: Genome id。
        domain_id: 域 id。
        conflict_waiver: 豁免（须记入 approval_record.exceptions）。
        require_named_approver: True 时名册 approver 空则硬失败。
    """
    who = (actor or "").strip()
    if conflict_waiver:
        return {
            "ok": True,
            "waived": True,
            "code": "",
            "reason": "conflict_waiver",
            "actor": who,
        }
    entry = lookup_raci_entry(genome_id=genome_id, domain_id=domain_id)
    if not entry:
        # 名册无行：不阻断日常沙箱批准；标记 gap
        if require_named_approver:
            return {
                "ok": False,
                "code": "evo.raci_gap",
                "reason": "roster_entry_missing",
                "actor": who,
            }
        return {
            "ok": True,
            "gap": True,
            "code": "",
            "reason": "roster_entry_missing",
            "actor": who,
        }
    owner = str(entry.get("owner") or "").strip()
    approver = str(entry.get("approver") or "").strip()
    if not approver:
        if require_named_approver:
            return {
                "ok": False,
                "code": "evo.raci_gap",
                "reason": "approver_unfilled",
                "owner": owner,
                "actor": who,
                "genome_id": entry.get("genome_id"),
            }
        # 仍强制：actor 不得等于 owner
        if who and owner and who.lower() == owner.lower():
            return {
                "ok": False,
                "code": "evo.raci_conflict",
                "reason": "owner_cannot_be_sole_approver",
                "owner": owner,
                "actor": who,
                "genome_id": entry.get("genome_id"),
            }
        return {
            "ok": True,
            "gap": True,
            "code": "",
            "reason": "approver_unfilled",
            "owner": owner,
            "actor": who,
            "genome_id": entry.get("genome_id"),
        }
    if who and owner and who.lower() == owner.lower() and who.lower() == approver.lower():
        return {
            "ok": False,
            "code": "evo.raci_conflict",
            "reason": "owner_is_sole_approver",
            "owner": owner,
            "approver": approver,
            "actor": who,
        }
    if who and owner and who.lower() == owner.lower():
        return {
            "ok": False,
            "code": "evo.raci_conflict",
            "reason": "owner_cannot_approve_alone",
            "owner": owner,
            "approver": approver,
            "actor": who,
            "genome_id": entry.get("genome_id"),
        }
    return {
        "ok": True,
        "gap": False,
        "owner": owner,
        "approver": approver,
        "actor": who,
        "genome_id": entry.get("genome_id"),
        "security_veto": entry.get("security_veto") or "",
    }
