"""进化代谢预算基因座 evo.budget_limits.v1（D.evolution；L9/B6 草案）。

非目标：不调用 set_budget_policy / approve_budget；不关掉 HUMAN_GATE；
不改全局选模。批准仅写沙箱回执；热路径仍走 evo_compute.budget 既有门。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.evo_budget_genome")

EVO_BUDGET_LIMITS_GENOME_ID = "evo.budget_limits.v1"

# 离散档：对照 default_budget_policy 量级，仅回执语义，不热写 policy.json
BUDGET_TIERS = ("pilot", "standard", "expanded")
APPLY_SCOPES = ("receipt_only",)


def evo_budget_limits_genome_spec() -> Dict[str, Any]:
    """返回进化预算上限 Genome 契约。

    Returns:
        可 register_genome 的字典。
    """
    return {
        "genome_id": EVO_BUDGET_LIMITS_GENOME_ID,
        "domain_id": "D.evolution",
        "target": "evolution.budget_limits",
        "representation": "discrete",
        "fields": [
            {"name": "budget_tier", "type": "enum", "values": list(BUDGET_TIERS)},
            {"name": "apply_scope", "type": "enum", "values": list(APPLY_SCOPES)},
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "must_not_disable_human_gate",
            "must_not_auto_approve_budget",
            "must_not_call_set_budget_policy",
            "sandbox_default",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "evo.budget_headroom.v1",
        "rollback": "versioned_config",
        "risk_class": "medium",
        "mutable": True,
        "pilot": False,
        "evolution_genome": True,
        "sandbox_only": True,
    }


def register_evo_budget_limits_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 evo.budget_limits.v1。

    Args:
        persist: 是否落盘 Registry。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(evo_budget_limits_genome_spec(), persist=persist)


def default_evo_budget_genes() -> Dict[str, str]:
    """默认保守档：pilot + 仅回执。"""
    return {"budget_tier": "pilot", "apply_scope": "receipt_only"}


def _receipt_path(tenant_id: str) -> Path:
    tid = "".join(
        c if c.isalnum() or c in "._-" else "_"
        for c in ((tenant_id or "default").strip() or "default")
    )[:64]
    return Path(get_aiplat_home()) / "digital_human" / "evo_budget_genes" / f"{tid}.json"


def write_evo_budget_gene_receipt(
    *,
    genes: Dict[str, Any],
    tenant_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入进化预算回执（不改 evo_compute.budget 策略、不自动批准）。

    Args:
        genes: 等位基因。
        tenant_id: 租户。
        proposal_id: 提案 id。
    """
    tid = (tenant_id or "default").strip() or "default"
    clean = default_evo_budget_genes()
    if str(genes.get("budget_tier") or "") in BUDGET_TIERS:
        clean["budget_tier"] = str(genes["budget_tier"])
    if str(genes.get("apply_scope") or "") in APPLY_SCOPES:
        clean["apply_scope"] = str(genes["apply_scope"])
    else:
        clean["apply_scope"] = "receipt_only"
    row = {
        "schema": "aiplat.dh_evo_budget_genes.v1",
        "genome_id": EVO_BUDGET_LIMITS_GENOME_ID,
        "domain_id": "D.evolution",
        "tenant_id": tid,
        "genes": clean,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "budget_approved": False,
        "note": (
            "receipt only; does not call set_budget_policy/approve_budget; "
            "does not disable HUMAN_GATE"
        ),
    }
    path = _receipt_path(tid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def load_evo_budget_gene_receipt(*, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """读取进化预算回执。

    Args:
        tenant_id: 租户。
    """
    path = _receipt_path(tenant_id or "default")
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("evo budget genes unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def void_evo_budget_gene_receipt(*, tenant_id: str = "", reason: str = "") -> Dict[str, Any]:
    """作废进化预算回执。

    Args:
        tenant_id: 租户。
        reason: 原因。
    """
    path = _receipt_path(tenant_id or "default")
    if not path.is_file():
        return {"ok": True, "voided": False, "reason": "absent"}
    bak = path.with_suffix(path.suffix + f".bak.{int(time.time())}")
    try:
        path.replace(bak)
    except OSError as e:
        return {"ok": False, "reason": str(e)[:120]}
    return {
        "ok": True,
        "voided": True,
        "backup": str(bak),
        "void_reason": (reason or "")[:200],
        "production_model_changed": False,
    }


def propose_evo_budget_limits_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 budget_genome 待批。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 显式 genes；缺省 pilot + receipt_only。
    """
    from core.apps.digital_human.service.evolution_proposals import (
        STATUS_HUMAN_GATE,
        create_evolution_proposal,
        list_evolution_proposals,
    )
    from core.harness.evo_compute.genome_registry import get_genome

    tid = (tenant_id or "default").strip() or "default"
    if not get_genome(EVO_BUDGET_LIMITS_GENOME_ID).get("ok"):
        register_evo_budget_limits_genome(persist=True)

    for row in list_evolution_proposals(kind="budget_genome", limit=80):
        if str(row.get("status") or "") != STATUS_HUMAN_GATE:
            continue
        if str(row.get("tenant_id") or "default") == tid:
            return {
                "ok": True,
                "deduped": True,
                "proposal": row,
                "production_model_changed": False,
                "e5_claimed": False,
            }

    g = dict(genes or default_evo_budget_genes())
    if str(g.get("apply_scope") or "") not in APPLY_SCOPES:
        g["apply_scope"] = "receipt_only"
    return create_evolution_proposal(
        kind="budget_genome",
        title=f"进化预算档：{g.get('budget_tier')}",
        summary=(
            "登记 evo.budget_limits.v1 草案回执档；"
            "批准只写回执，不改 budget 策略、不自动 approve、不关 HUMAN_GATE。"
        ),
        payload={
            "genome_id": EVO_BUDGET_LIMITS_GENOME_ID,
            "domain_id": "D.evolution",
            "genes": g,
            "sandbox_only": True,
            "fingerprint": f"evo_budget:{tid}:{g.get('budget_tier')}:{g.get('apply_scope')}",
            "guidance": "同意→写 evo_budget_genes 回执；拒绝→丢弃；真改限额仍走 approve_budget",
        },
        tenant_id=tid,
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )
