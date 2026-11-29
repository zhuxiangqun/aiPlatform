"""进化实验（Experiment）最小台账 — EV16 产品化起步。

非目标：不跑搜索器；不写生产；不宣称 E5。
存储：~/.aiplat/digital_human/evolution_experiments.jsonl
"""
from __future__ import annotations

import json
import logging
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.evolution_experiments")

_DOMAIN_RE = re.compile(r"^D\.[a-z][a-z0-9_]*$")
_ALLOWED_DOMAINS = frozenset(
    {
        "D.exec",
        "D.knowledge",
        "D.context",
        "D.memory",
        "D.eval",
        "D.fde",
        "D.quality",
        "D.interaction",
        "D.model",
        "D.governance",
        "D.security",
        "D.factory",
        "D.infra",
        "D.constitution",
        "D.evolution",
    }
)


def _store_path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "evolution_experiments.jsonl"


def _clear_experiments_for_tests() -> None:
    """单测清理实验文件。"""
    path = _store_path()
    if path.is_file():
        path.unlink()


def _append_row(row: Dict[str, Any]) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def list_evolution_experiments(*, limit: int = 50, status: Optional[str] = None) -> List[Dict[str, Any]]:
    """列出进化实验（新→旧）。

    Args:
        limit: 最多条数。
        status: 按状态过滤（可选）。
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
            if not isinstance(obj, dict):
                continue
            if status and str(obj.get("status") or "") != status:
                continue
            rows.append(obj)
    except OSError:
        return []
    rows.reverse()
    return rows[: max(1, int(limit))]


def get_evolution_experiment(experiment_id: str) -> Optional[Dict[str, Any]]:
    """按 id 取实验。

    Args:
        experiment_id: 实验 id。
    """
    eid = (experiment_id or "").strip()
    if not eid:
        return None
    for row in list_evolution_experiments(limit=500):
        if str(row.get("experiment_id") or "") == eid:
            return row
    return None


def create_evolution_experiment(
    *,
    domain_id: str,
    genome_id: str,
    hypothesis: str,
    budget_ref: str,
    evaluation_profile: str,
    owner: str = "",
    risk_class: str = "medium",
    production_write_intent: bool = False,
    experiment_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """创建实验对象（默认 draft；e5_claimed 恒 false）。

    Args:
        domain_id: 系统进化域 `D.*`。
        genome_id: 已登记或拟用 Genome id。
        hypothesis: 一句话假设。
        budget_ref: 预算引用。
        evaluation_profile: 评估配置版本。
        owner: 负责人。
        risk_class: low|medium|high。
        production_write_intent: 是否意图写生产（默认 false）。
        experiment_id: 可选显式 id。
        proposal_id: 可选关联提案。
    """
    did = (domain_id or "").strip()
    if did not in _ALLOWED_DOMAINS or not _DOMAIN_RE.match(did):
        return {"ok": False, "reason": "invalid_domain_id", "domain_id": did}
    if did == "D.constitution":
        return {"ok": False, "reason": "domain_sealed", "domain_id": did}
    gid = (genome_id or "").strip()
    if not gid:
        return {"ok": False, "reason": "genome_id_required"}
    hyp = (hypothesis or "").strip()
    if not hyp:
        return {"ok": False, "reason": "hypothesis_required"}
    budget = (budget_ref or "").strip()
    if not budget:
        return {"ok": False, "reason": "budget_ref_required"}
    profile = (evaluation_profile or "").strip()
    if not profile:
        return {"ok": False, "reason": "evaluation_profile_required"}
    if production_write_intent:
        # 允许登记意图，但不得因此宣称 E5 / 自动写生产
        pass
    rc = (risk_class or "medium").strip().lower()
    if rc not in ("low", "medium", "high"):
        rc = "medium"
    eid = (experiment_id or "").strip() or f"exp_{uuid.uuid4().hex[:12]}"
    if get_evolution_experiment(eid):
        return {"ok": False, "reason": "duplicate_experiment_id", "experiment_id": eid}
    now = int(time.time())
    row: Dict[str, Any] = {
        "schema_kind": "evolution_experiment",
        "experiment_id": eid,
        "domain_id": did,
        "genome_id": gid,
        "hypothesis": hyp[:500],
        "budget_ref": budget[:200],
        "evaluation_profile": profile[:200],
        "production_write_intent": bool(production_write_intent),
        "e5_claimed": False,
        "owner": (owner or "platform-oncall").strip()[:80],
        "risk_class": rc,
        "status": "draft",
        "proposal_id": (proposal_id or "").strip()[:64],
        "created_at": now,
        "updated_at": now,
        "proxy": False,
        "honesty_locks": {
            "e5_claimed": False,
            "certified": False,
            "production_write": False,
            "feeds_production_routing": False,
            "claim_eligible": False,
        },
    }
    _append_row(row)
    return {"ok": True, "experiment": row, "e5_claimed": False}


def assert_search_bound_to_experiment(
    *,
    experiment_id: str = "",
    budget_ref: str = "",
) -> Dict[str, Any]:
    """搜索前绑定检查：无实验/预算 → evo.unmanaged_search（Neg-UM）。

    Args:
        experiment_id: 实验 id。
        budget_ref: 预算引用（可与实验内一致）。
    """
    eid = (experiment_id or "").strip()
    if not eid:
        return {"ok": False, "code": "evo.unmanaged_search", "reason": "experiment_id_required"}
    exp = get_evolution_experiment(eid)
    if not exp:
        return {"ok": False, "code": "evo.unmanaged_search", "reason": "experiment_not_found"}
    if exp.get("e5_claimed") is True:
        return {"ok": False, "code": "evo.e5_claim_forbidden", "reason": "e5_claimed"}
    br = (budget_ref or "").strip() or str(exp.get("budget_ref") or "")
    if not br:
        return {"ok": False, "code": "evo.unmanaged_search", "reason": "budget_ref_required"}
    return {
        "ok": True,
        "experiment_id": eid,
        "budget_ref": br,
        "domain_id": exp.get("domain_id"),
        "genome_id": exp.get("genome_id"),
    }


def resolve_search_experiment_bind(
    *,
    experiment_id: str = "",
    budget_ref: str = "",
    allow_unmanaged_search: bool = True,
) -> Dict[str, Any]:
    """统一搜索入口绑定：受管硬失败或标记 unmanaged（套件兼容）。

    Args:
        experiment_id: 实验 id。
        budget_ref: 预算引用。
        allow_unmanaged_search: True 时缺实验仅标记；False 或 env 强制则 hard_fail。

    Returns:
        ``hard_fail`` / ``experiment_bind`` / 可选 ``error``/``reason``。
    """
    import os

    eid = str(experiment_id or "").strip()
    require = (not allow_unmanaged_search) or (
        str(os.environ.get("AIPLAT_EVO_REQUIRE_EXPERIMENT") or "").strip().lower()
        in ("1", "true", "yes", "on")
    )
    if not require and not eid:
        return {
            "hard_fail": False,
            "experiment_bind": {
                "ok": True,
                "unmanaged": True,
                "reason": "no_experiment_id",
            },
        }
    try:
        bound = assert_search_bound_to_experiment(
            experiment_id=eid,
            budget_ref=str(budget_ref or "").strip(),
        )
    except Exception as e:
        if require:
            return {
                "hard_fail": True,
                "error": "evo.unmanaged_search",
                "reason": f"bind_check_failed:{e}",
                "experiment_bind": {"ok": False, "unmanaged": True, "reason": str(e)[:120]},
            }
        return {
            "hard_fail": False,
            "experiment_bind": {"ok": False, "unmanaged": True, "reason": str(e)[:120]},
        }
    if not bound.get("ok"):
        code = bound.get("code") or "evo.unmanaged_search"
        if require:
            return {
                "hard_fail": True,
                "error": code,
                "reason": bound.get("reason"),
                "experiment_bind": {
                    "ok": False,
                    "unmanaged": True,
                    "code": code,
                    "reason": bound.get("reason"),
                },
            }
        return {
            "hard_fail": False,
            "experiment_bind": {
                "ok": False,
                "unmanaged": True,
                "code": code,
                "reason": bound.get("reason"),
            },
        }
    return {
        "hard_fail": False,
        "experiment_bind": {
            "ok": True,
            "unmanaged": False,
            "experiment_id": bound.get("experiment_id"),
            "budget_ref": bound.get("budget_ref"),
            "domain_id": bound.get("domain_id"),
        },
    }


def assert_production_express_allowed(
    *,
    status: str = "",
    approval_expires_at: int = 0,
    e5_claimed: bool = False,
    now: Optional[int] = None,
) -> Dict[str, Any]:
    """生产表达前门禁（Neg-HG / Neg-E5）。

    Args:
        status: 候选/提案状态。
        approval_expires_at: 批准过期 unix 秒；0 表示未设（APPROVED 仍须有 HG 历史）。
        e5_claimed: 回执是否宣称 E5。
        now: 可选时钟（单测）。
    """
    if e5_claimed:
        return {"ok": False, "code": "evo.e5_claim_forbidden", "reason": "e5_claimed"}
    st = (status or "").strip().upper()
    ts = int(now if now is not None else time.time())
    # 未经过人批或已拒绝
    if st in (
        "",
        "DRAFT",
        "HUMAN_GATE",
        "REJECTED",
        "HUMAN_REJECTED",
        "SAFETY_REJECTED",
        "EXPIRED",
        "SUPERSEDED",
        "ROLLED_BACK",
        "RETIRED",
    ):
        return {"ok": False, "code": "evo.human_gate_required", "reason": f"status={st or 'empty'}"}
    if st in ("APPROVED", "APPLIED", "CANARY", "PRODUCTION"):
        exp = int(approval_expires_at or 0)
        if exp and ts > exp:
            return {"ok": False, "code": "evo.human_gate_required", "reason": "approval_expired"}
        return {"ok": True, "status": st}
    return {"ok": False, "code": "evo.human_gate_required", "reason": f"status={st}"}
