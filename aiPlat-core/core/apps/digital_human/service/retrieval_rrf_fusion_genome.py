"""知识检索 RRF 融合基因座 retrieval.rrf_fusion.v1（D.knowledge；L2/B8）。

非目标：不改 hybrid_retriever 热路径、不改 retrieval.params 生产档、不改选模。
批准仅写沙箱回执；融合权重评测仍走 evo_compute 离线 / 人批路径。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.rrf_fusion_genome")

RETRIEVAL_RRF_FUSION_GENOME_ID = "retrieval.rrf_fusion.v1"

# 离散档：融合侧偏 / RRF k 档；仅回执语义
FUSION_PROFILES = ("balanced", "wiki_heavy", "graph_heavy", "kb_heavy")
RRF_K_TIERS = ("tight", "standard", "loose")
APPLY_SCOPES = ("receipt_only", "sandbox_probe")


def retrieval_rrf_fusion_genome_spec() -> Dict[str, Any]:
    """返回 RRF 融合 Genome 契约。

    Returns:
        可 register_genome 的字典。
    """
    return {
        "genome_id": RETRIEVAL_RRF_FUSION_GENOME_ID,
        "domain_id": "D.knowledge",
        "target": "knowledge.rrf_fusion",
        "representation": "discrete",
        "fields": [
            {"name": "fusion_profile", "type": "enum", "values": list(FUSION_PROFILES)},
            {"name": "rrf_k_tier", "type": "enum", "values": list(RRF_K_TIERS)},
            {"name": "apply_scope", "type": "enum", "values": list(APPLY_SCOPES)},
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "must_not_rewrite_hybrid_retriever",
            "must_not_change_retrieval_params_hot",
            "sandbox_default",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "knowledge.citation_hit_rate.v1",
        "rollback": "versioned_config",
        "risk_class": "medium",
        "mutable": True,
        "pilot": False,
        "knowledge_genome": True,
        "sandbox_only": True,
    }


def register_retrieval_rrf_fusion_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 retrieval.rrf_fusion.v1。

    Args:
        persist: 是否落盘 Registry。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(retrieval_rrf_fusion_genome_spec(), persist=persist)


def default_rrf_fusion_genes() -> Dict[str, str]:
    """默认保守档：balanced + standard k + 仅回执。"""
    return {
        "fusion_profile": "balanced",
        "rrf_k_tier": "standard",
        "apply_scope": "receipt_only",
    }


def _receipt_path(tenant_id: str) -> Path:
    tid = "".join(
        c if c.isalnum() or c in "._-" else "_"
        for c in ((tenant_id or "default").strip() or "default")
    )[:64]
    return Path(get_aiplat_home()) / "digital_human" / "rrf_fusion_genes" / f"{tid}.json"


def write_rrf_fusion_gene_receipt(
    *,
    genes: Dict[str, Any],
    tenant_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入 RRF 融合回执（不改 hybrid_retriever / 检索热路径）。

    Args:
        genes: 等位基因。
        tenant_id: 租户。
        proposal_id: 提案 id。
    """
    tid = (tenant_id or "default").strip() or "default"
    clean = default_rrf_fusion_genes()
    if str(genes.get("fusion_profile") or "") in FUSION_PROFILES:
        clean["fusion_profile"] = str(genes["fusion_profile"])
    if str(genes.get("rrf_k_tier") or "") in RRF_K_TIERS:
        clean["rrf_k_tier"] = str(genes["rrf_k_tier"])
    if str(genes.get("apply_scope") or "") in APPLY_SCOPES:
        clean["apply_scope"] = str(genes["apply_scope"])
    else:
        clean["apply_scope"] = "receipt_only"
    row = {
        "schema": "aiplat.dh_rrf_fusion_genes.v1",
        "genome_id": RETRIEVAL_RRF_FUSION_GENOME_ID,
        "domain_id": "D.knowledge",
        "tenant_id": tid,
        "genes": clean,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": (
            "receipt only; does not rewrite hybrid_retriever "
            "or retrieval.params hot path"
        ),
    }
    path = _receipt_path(tid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def load_rrf_fusion_gene_receipt(*, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """读取 RRF 融合回执。

    Args:
        tenant_id: 租户。
    """
    path = _receipt_path(tenant_id or "default")
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("rrf fusion genes unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def void_rrf_fusion_gene_receipt(*, tenant_id: str = "", reason: str = "") -> Dict[str, Any]:
    """作废 RRF 融合回执。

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


def propose_retrieval_rrf_fusion_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 rrf_fusion_genome 待批。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 显式 genes；缺省保守默认。
    """
    from core.apps.digital_human.service.evolution_proposals import (
        STATUS_HUMAN_GATE,
        create_evolution_proposal,
        list_evolution_proposals,
    )
    from core.harness.evo_compute.genome_registry import get_genome

    tid = (tenant_id or "default").strip() or "default"
    if not get_genome(RETRIEVAL_RRF_FUSION_GENOME_ID).get("ok"):
        register_retrieval_rrf_fusion_genome(persist=True)

    for row in list_evolution_proposals(kind="rrf_fusion_genome", limit=80):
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

    g = dict(genes or default_rrf_fusion_genes())
    if str(g.get("apply_scope") or "") not in APPLY_SCOPES:
        g["apply_scope"] = "receipt_only"
    return create_evolution_proposal(
        kind="rrf_fusion_genome",
        title=f"RRF 融合：{g.get('fusion_profile')}/{g.get('rrf_k_tier')}",
        summary=(
            "登记 retrieval.rrf_fusion.v1 沙箱回执档；"
            "批准只写回执，不改 hybrid_retriever / 检索热路径。"
        ),
        payload={
            "genome_id": RETRIEVAL_RRF_FUSION_GENOME_ID,
            "domain_id": "D.knowledge",
            "genes": g,
            "sandbox_only": True,
            "fingerprint": (
                f"rrf:{tid}:{g.get('fusion_profile')}:"
                f"{g.get('rrf_k_tier')}:{g.get('apply_scope')}"
            ),
            "guidance": "同意→写 rrf_fusion_genes 回执；拒绝→丢弃；评测仍离线",
        },
        tenant_id=tid,
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )


def probe_retrieval_eval_bridge(*, tenant_id: str = "") -> Dict[str, Any]:
    """L2：读 RRF 回执 → 可选评测桥草稿（只读；禁改检索热路径）。

    Args:
        tenant_id: 租户。

    Returns:
        eval_bridge 草稿 + 诚实锁；不触碰 hybrid_retriever。
    """
    from core.harness.evo_compute.genome_registry import get_genome
    from core.harness.knowledge.domain_router import DomainRouter

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    registered = bool(get_genome(RETRIEVAL_RRF_FUSION_GENOME_ID).get("ok"))
    receipt = load_rrf_fusion_gene_receipt(tenant_id=tid)
    genes = {}
    if isinstance(receipt, dict) and isinstance(receipt.get("genes"), dict):
        genes = dict(receipt.get("genes") or {})
    eligible = bool(genes) or registered
    bridge = {
        "schema": "aiplat.retrieval_eval_bridge.v1",
        "status": "draft" if eligible else "unavailable",
        "evaluation_ref": "knowledge.citation_hit_rate.v1",
        "genome_id": RETRIEVAL_RRF_FUSION_GENOME_ID,
        "genes_snapshot": genes,
        "mode": "offline_holdout_compare",
        "applied": False,
        "hot_path_changed": False,
        "hybrid_retriever_touched": False,
        "retrieval_params_hot_changed": False,
        "note": (
            "可选评测桥草稿：对照 citation/holdout；"
            "不改 hybrid_retriever / retrieval.params 热路径"
        ),
    }
    return {
        "ok": True,
        "tenant_id": tid,
        "registered": registered,
        "has_receipt": bool(isinstance(receipt, dict)),
        "eligible": eligible,
        "eval_bridge": bridge,
        "production_write": False,
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "L2 retrieval↔eval bridge probe; read-only",
    }
