"""实现侧 core_ready 批准文书只读查询。

权威：``reports/products/evolution-system/v1.0/core-approval-record.json``
（人类可读副本：同目录 ``core-approval-record.md``）。

非目标：不改负向套件回执；不宣称 certified/E5；不代替人事系统。
覆盖路径：环境变量 ``AIPLAT_EVO_CORE_APPROVAL_RECORD``。
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.harness.evo_compute.honesty import with_honesty_locks

logger = logging.getLogger("aiplat.evo_compute.core_approval")

_REPO_DEFAULT = (
    Path(__file__).resolve().parents[4]
    / "reports"
    / "products"
    / "evolution-system"
    / "v1.0"
    / "core-approval-record.json"
)


def _record_path() -> Path:
    env = str(os.environ.get("AIPLAT_EVO_CORE_APPROVAL_RECORD") or "").strip()
    if env:
        return Path(env)
    return _REPO_DEFAULT


def _load_raw(path: Path) -> Dict[str, Any]:
    """读 JSON 批准文书。

    Args:
        path: 文书路径。
    """
    if not path.is_file():
        return {
            "ok": False,
            "reason": "approval_record_missing",
            "path": str(path),
        }
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        return {
            "ok": False,
            "reason": f"approval_record_parse_error:{e}",
            "path": str(path),
        }
    if not isinstance(raw, dict):
        return {
            "ok": False,
            "reason": "approval_record_invalid",
            "path": str(path),
        }
    return {"ok": True, "path": str(path), "raw": raw}


def get_evo_core_approval_status(
    *,
    include_raci: bool = True,
    include_negatives_hint: bool = True,
) -> Dict[str, Any]:
    """只读：实现侧 ``core_ready`` 以批准文书为准。

    Args:
        include_raci: 是否附带名册 ``core_ready_eligible``。
        include_negatives_hint: 是否附带「套件字段恒 false」提示。

    Returns:
        含 ``core_ready``（来自文书）、``authority``、诚实锁；
        负向套件回执字段不在此抬升。
    """
    path = _record_path()
    loaded = _load_raw(path)
    base: Dict[str, Any] = {
        "ok": False,
        "authority": "core_approval_record",
        "path": str(path),
        "record_id": "",
        "decision": "missing",
        "core_ready": False,
        "certified": False,
        "e5_claimed": False,
        "approval_date": "",
        "approvers": [],
        "conditions": [],
        "evidence_pack_refs": [],
        "human_doc_ref": "",
        "suite_core_ready_field": False,
        "note": (
            "badge authority = signed JSON/MD record; "
            "negatives_suite.core_ready stays false by design"
        ),
    }
    if not loaded.get("ok"):
        base["reason"] = loaded.get("reason") or "load_failed"
        return with_honesty_locks(base)

    raw = loaded["raw"]
    decision = str(raw.get("decision") or "").strip()
    claimed = bool(raw.get("core_ready")) and decision == "core_ready_approved"
    # 文书宣称 certified/E5 也强制压回 false（防御误填）
    if bool(raw.get("certified")) or bool(raw.get("e5_claimed")):
        logger.warning(
            "core approval record attempted certified/e5; forced false path=%s",
            path,
        )
    approvers: List[Dict[str, Any]] = []
    for row in raw.get("approvers") or []:
        if isinstance(row, dict):
            approvers.append(dict(row))

    out: Dict[str, Any] = {
        "ok": True,
        "authority": "core_approval_record",
        "path": str(path),
        "record_id": str(raw.get("record_id") or ""),
        "decision": decision or "unknown",
        "status": str(raw.get("status") or ""),
        "core_ready": claimed,
        "certified": False,
        "e5_claimed": False,
        "approval_date": str(raw.get("approval_date") or ""),
        "author": str(raw.get("author") or ""),
        "approvers": approvers,
        "conditions": list(raw.get("conditions") or [])
        if isinstance(raw.get("conditions"), list)
        else [],
        "evidence_pack_refs": list(raw.get("evidence_pack_refs") or [])
        if isinstance(raw.get("evidence_pack_refs"), list)
        else [],
        "human_doc_ref": str(raw.get("human_doc_ref") or ""),
        "suite_core_ready_field": False,
        "note": str(raw.get("honesty") or base["note"]),
    }

    if include_raci:
        try:
            from core.apps.digital_human.service.evolution_raci import load_raci_roster

            raci = load_raci_roster()
            out["raci"] = {
                "ok": bool(raci.get("ok")),
                "core_ready_eligible": bool(raci.get("core_ready_eligible")),
                "signoff_filled": bool((raci.get("signoff") or {}).get("filled")),
                "approver_gaps": raci.get("approver_gaps") or [],
                "path": raci.get("path") or "",
            }
            # 名册未签则文书宣称也不予对外抬升
            if claimed and not raci.get("core_ready_eligible"):
                out["core_ready"] = False
                out["decision_effective"] = "blocked_raci"
                out["note"] = (
                    "record claims core_ready but RACI not eligible; "
                    "effective core_ready=false"
                )
            else:
                out["decision_effective"] = decision if claimed else decision
        except Exception as e:
            out["raci"] = {"ok": False, "reason": str(e)[:200]}
            out["decision_effective"] = "raci_check_error"
    else:
        out["decision_effective"] = decision if claimed else decision

    if include_negatives_hint:
        out["negatives_hint"] = {
            "suite_core_ready_field": False,
            "use_field": "n21_core_negatives_ok / passed / total",
            "note": "green suite ≠ badge; see this status API for documentary core_ready",
        }

    return with_honesty_locks(
        out,
        claim_eligible=False,
        production_write=False,
        feeds_production_routing=False,
    )


def assert_core_ready_documented(*, require: bool = True) -> Dict[str, Any]:
    """门禁辅助：文书 ``core_ready`` 是否有效。

    Args:
        require: True 时未批准返回 ok=False；False 时仅报告。
    """
    st = get_evo_core_approval_status()
    ready = bool(st.get("core_ready"))
    out = {
        "ok": ready if require else True,
        "core_ready": ready,
        "require": bool(require),
        "record_id": st.get("record_id") or "",
        "decision_effective": st.get("decision_effective") or st.get("decision"),
        "path": st.get("path") or "",
        "reason": "" if ready else "core_ready_not_documented",
        "certified": False,
        "e5_claimed": False,
    }
    return with_honesty_locks(out)
