"""进化代谢种群规模基因座 evo.population_size.v1（D.evolution；L9/B9 草案）。

非目标：不改 orchestrator/ga/battery 默认 population_size；不关掉 HUMAN_GATE；
不改全局选模。批准仅写沙箱回执。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.evo_population_genome")

EVO_POPULATION_SIZE_GENOME_ID = "evo.population_size.v1"

# 离散档：对照 orchestrator 默认 ~8；仅回执语义
POPULATION_TIERS = ("tiny", "small", "medium", "large")
APPLY_SCOPES = ("receipt_only",)


def evo_population_size_genome_spec() -> Dict[str, Any]:
    """返回进化种群规模 Genome 契约。

    Returns:
        可 register_genome 的字典。
    """
    return {
        "genome_id": EVO_POPULATION_SIZE_GENOME_ID,
        "domain_id": "D.evolution",
        "target": "evolution.population_size",
        "representation": "discrete",
        "fields": [
            {
                "name": "population_tier",
                "type": "enum",
                "values": list(POPULATION_TIERS),
            },
            {"name": "apply_scope", "type": "enum", "values": list(APPLY_SCOPES)},
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "must_not_disable_human_gate",
            "must_not_change_orchestrator_default",
            "sandbox_default",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "evo.candidate_repro_rate.v1",
        "rollback": "versioned_config",
        "risk_class": "medium",
        "mutable": True,
        "pilot": False,
        "evolution_genome": True,
        "sandbox_only": True,
    }


def register_evo_population_size_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 evo.population_size.v1。

    Args:
        persist: 是否落盘 Registry。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(evo_population_size_genome_spec(), persist=persist)


def default_evo_population_genes() -> Dict[str, str]:
    """默认保守档：small + 仅回执。"""
    return {"population_tier": "small", "apply_scope": "receipt_only"}


def _receipt_path(tenant_id: str) -> Path:
    tid = "".join(
        c if c.isalnum() or c in "._-" else "_"
        for c in ((tenant_id or "default").strip() or "default")
    )[:64]
    return (
        Path(get_aiplat_home())
        / "digital_human"
        / "evo_population_genes"
        / f"{tid}.json"
    )


def write_evo_population_gene_receipt(
    *,
    genes: Dict[str, Any],
    tenant_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入种群规模回执（不改 orchestrator/ga 默认）。

    Args:
        genes: 等位基因。
        tenant_id: 租户。
        proposal_id: 提案 id。
    """
    tid = (tenant_id or "default").strip() or "default"
    clean = default_evo_population_genes()
    if str(genes.get("population_tier") or "") in POPULATION_TIERS:
        clean["population_tier"] = str(genes["population_tier"])
    if str(genes.get("apply_scope") or "") in APPLY_SCOPES:
        clean["apply_scope"] = str(genes["apply_scope"])
    else:
        clean["apply_scope"] = "receipt_only"
    row = {
        "schema": "aiplat.dh_evo_population_genes.v1",
        "genome_id": EVO_POPULATION_SIZE_GENOME_ID,
        "domain_id": "D.evolution",
        "tenant_id": tid,
        "genes": clean,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": (
            "receipt only; does not change orchestrator/ga/battery "
            "population_size defaults; does not disable HUMAN_GATE"
        ),
    }
    path = _receipt_path(tid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def load_evo_population_gene_receipt(*, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """读取种群规模回执。

    Args:
        tenant_id: 租户。
    """
    path = _receipt_path(tenant_id or "default")
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("evo population genes unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def void_evo_population_gene_receipt(
    *, tenant_id: str = "", reason: str = ""
) -> Dict[str, Any]:
    """作废种群规模回执。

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


def propose_evo_population_size_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 population_genome 待批。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 显式 genes；缺省 small + receipt_only。
    """
    from core.apps.digital_human.service.evolution_proposals import (
        STATUS_HUMAN_GATE,
        create_evolution_proposal,
        list_evolution_proposals,
    )
    from core.harness.evo_compute.genome_registry import get_genome

    tid = (tenant_id or "default").strip() or "default"
    if not get_genome(EVO_POPULATION_SIZE_GENOME_ID).get("ok"):
        register_evo_population_size_genome(persist=True)

    for row in list_evolution_proposals(kind="population_genome", limit=80):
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

    g = dict(genes or default_evo_population_genes())
    if str(g.get("apply_scope") or "") not in APPLY_SCOPES:
        g["apply_scope"] = "receipt_only"
    return create_evolution_proposal(
        kind="population_genome",
        title=f"进化种群档：{g.get('population_tier')}",
        summary=(
            "登记 evo.population_size.v1 草案回执档；"
            "批准只写回执，不改 orchestrator 默认种群、不关 HUMAN_GATE。"
        ),
        payload={
            "genome_id": EVO_POPULATION_SIZE_GENOME_ID,
            "domain_id": "D.evolution",
            "genes": g,
            "sandbox_only": True,
            "fingerprint": (
                f"evo_pop:{tid}:{g.get('population_tier')}:{g.get('apply_scope')}"
            ),
            "guidance": "同意→写 evo_population_genes 回执；拒绝→丢弃",
        },
        tenant_id=tid,
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )
