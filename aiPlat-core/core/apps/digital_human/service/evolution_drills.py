"""进化回滚演练台账（EV19）— 挂钩标准证据目录。

非目标：不写生产；不宣称演练制度已产品化 / E5。
本地：~/.aiplat/digital_human/evolution_drills.jsonl
证据副本：reports/products/evolution-system/v1.0/drills/（若可写）
"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.evolution_drills")

_REPO_DRILLS = (
    Path(__file__).resolve().parents[5]
    / "reports"
    / "products"
    / "evolution-system"
    / "v1.0"
    / "drills"
)


def _store_path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "evolution_drills.jsonl"


def _evidence_dir() -> Path:
    env = str(os.environ.get("AIPLAT_EVO_DRILL_EVIDENCE_DIR") or "").strip()
    if env:
        return Path(env)
    return _REPO_DRILLS


def _clear_drills_for_tests() -> None:
    """单测清理本地演练台账。"""
    path = _store_path()
    if path.is_file():
        path.unlink()


def _append_local(row: Dict[str, Any]) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _write_evidence_copy(row: Dict[str, Any]) -> Optional[str]:
    """写入标准证据目录副本；失败不阻断演练。"""
    try:
        d = _evidence_dir()
        d.mkdir(parents=True, exist_ok=True)
        name = f"{row.get('drill_id') or uuid.uuid4().hex}.json"
        path = d / name
        path.write_text(json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # 更新最新指针（便于运营面与评审）
        latest = d / "LATEST.json"
        latest.write_text(
            json.dumps(
                {
                    "drill_id": row.get("drill_id"),
                    "at": row.get("at"),
                    "ok": row.get("ok"),
                    "path": name,
                    "e5_claimed": False,
                    "note": "EV19 evidence pointer; not certified",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return str(path)
    except OSError:
        logger.debug("drill evidence copy failed", exc_info=True)
        return None


def list_evolution_drills(*, limit: int = 50) -> List[Dict[str, Any]]:
    """列出本地演练记录（新→旧）。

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
            if isinstance(obj, dict):
                rows.append(obj)
    except OSError:
        return []
    rows.reverse()
    return rows[: max(1, int(limit))]


def get_latest_evolution_drill() -> Optional[Dict[str, Any]]:
    """最近一条演练记录。"""
    rows = list_evolution_drills(limit=1)
    return rows[0] if rows else None


def record_evolution_drill(
    *,
    result: Dict[str, Any],
    actor: str = "drill-operator",
    kind: str = "human_gate_canary_rollback",
    persist_evidence: bool = True,
) -> Dict[str, Any]:
    """将演练回执写入本地台账 +（可选）标准证据目录。

    Args:
        result: drill 回执。
        actor: 操作人。
        kind: 演练类型。
        persist_evidence: 是否写 reports/.../drills。
    """
    now = int(time.time())
    drill_id = f"drill_{uuid.uuid4().hex[:12]}"
    row: Dict[str, Any] = {
        "schema_kind": "evolution_drill",
        "drill_id": drill_id,
        "kind": kind,
        "at": now,
        "actor": (actor or "drill-operator").strip()[:80],
        "ok": bool(result.get("ok")),
        "human_gate_ok": bool(result.get("human_gate_ok")),
        "canary_ok": bool(result.get("canary_ok")),
        "rollback_ok": bool(result.get("rollback_ok")),
        "candidate_id": result.get("candidate_id") or "",
        "status": result.get("status") or "",
        "production_write": False,
        "e5_claimed": False,
        "certified": False,
        "g1_complete": False,
        "evidence_standard_ref": "EV19",
        "result_summary": {
            "ok": bool(result.get("ok")),
            "rollback_ok": bool(result.get("rollback_ok")),
            "transitions": len(result.get("transitions") or []),
            "note": result.get("note") or "",
        },
        "honesty_locks": {
            "e5_claimed": False,
            "certified": False,
            "production_write": False,
            "feeds_production_routing": False,
            "claim_eligible": False,
        },
    }
    _append_local(row)
    evidence_path = None
    if persist_evidence:
        evidence_path = _write_evidence_copy(row)
        if evidence_path:
            row["evidence_path"] = evidence_path
            # 回写一行带路径（追加修正行，便于审计）
            try:
                _append_local(
                    {
                        "schema_kind": "evolution_drill_evidence_link",
                        "drill_id": drill_id,
                        "at": now,
                        "evidence_path": evidence_path,
                        "e5_claimed": False,
                    }
                )
            except OSError:
                logger.debug("drill evidence_path append failed", exc_info=True)
    return {
        "ok": True,
        "drill": row,
        "evidence_path": evidence_path,
        "e5_claimed": False,
        "production_write": False,
    }


def run_and_record_rollback_drill(
    *,
    candidate_id: str = "",
    actor: str = "drill-operator",
    evidence_ref: str = "ev19-drill",
    persist_evidence: bool = True,
) -> Dict[str, Any]:
    """执行 HG→Canary→Rollback 状态机演练并落 EV19 证据。

    Args:
        candidate_id: 候选 id。
        actor: 操作人。
        evidence_ref: 证据前缀。
        persist_evidence: 是否写标准证据目录。
    """
    from core.apps.evaluation.evo_compute_drill import run_human_gate_canary_rollback_drill

    cid = (candidate_id or "").strip() or f"ev19-{uuid.uuid4().hex[:8]}"
    result = run_human_gate_canary_rollback_drill(
        candidate_id=cid,
        actor=actor,
        evidence_ref=evidence_ref,
    )
    recorded = record_evolution_drill(
        result=result,
        actor=actor,
        kind="human_gate_canary_rollback",
        persist_evidence=persist_evidence,
    )
    out = dict(result)
    out["drill_record"] = recorded.get("drill")
    out["evidence_path"] = recorded.get("evidence_path")
    out["ev19_recorded"] = bool(recorded.get("ok"))
    out["e5_claimed"] = False
    out["production_write"] = False
    return out


def evolution_drill_ops_summary(*, limit: int = 20) -> Dict[str, Any]:
    """运营面演练摘要（供 status 快照）。

    Args:
        limit: 列表条数。
    """
    rows = list_evolution_drills(limit=limit)
    # 过滤掉 evidence_link 修正行
    drills = [r for r in rows if r.get("schema_kind") == "evolution_drill"]
    latest = drills[0] if drills else None
    now = int(time.time())
    age_days = None
    if latest and latest.get("at"):
        age_days = round((now - int(latest["at"])) / 86400.0, 2)
    return {
        "ok": True,
        "count": len(drills),
        "latest": latest,
        "latest_age_days": age_days,
        "periodic_sla_days": 30,
        "within_sla": bool(age_days is not None and age_days <= 30),
        "evidence_dir": str(_evidence_dir()),
        "e5_claimed": False,
        "note": "EV19 ops slice; SLA=30d advisory; not certified cadence",
    }
