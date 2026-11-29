"""执行域阶段组合基因座 pipeline.stage_combo.v1（D.exec；L1/B7）。

非目标：不改 PipelineEngine 配置、不触全局 SkillRouter、不改选模。
批准仅写沙箱回执；GA 搜索仍走 evo_compute 离线路径。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.stage_combo_genome")

PIPELINE_STAGE_COMBO_GENOME_ID = "pipeline.stage_combo.v1"

# 离散档：组合搜索模式 / 广度；仅回执语义
COMBO_MODES = ("serial_default", "parallel_safe", "ga_search")
SEARCH_BREADTHS = ("narrow", "medium", "wide")
APPLY_SCOPES = ("receipt_only", "sandbox_probe")


def pipeline_stage_combo_genome_spec() -> Dict[str, Any]:
    """返回流水线阶段组合 Genome 契约。

    Returns:
        可 register_genome 的字典。
    """
    return {
        "genome_id": PIPELINE_STAGE_COMBO_GENOME_ID,
        "domain_id": "D.exec",
        "target": "exec.pipeline_stage_combo",
        "representation": "discrete",
        "fields": [
            {"name": "combo_mode", "type": "enum", "values": list(COMBO_MODES)},
            {"name": "search_breadth", "type": "enum", "values": list(SEARCH_BREADTHS)},
            {"name": "apply_scope", "type": "enum", "values": list(APPLY_SCOPES)},
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "must_not_rewrite_pipeline_config",
            "must_not_touch_global_router",
            "sandbox_default",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "exec.stage_combo_replay.v1",
        "rollback": "versioned_config",
        "risk_class": "medium",
        "mutable": True,
        "pilot": False,
        "exec_genome": True,
        "sandbox_only": True,
    }


def register_pipeline_stage_combo_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 pipeline.stage_combo.v1。

    Args:
        persist: 是否落盘 Registry。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(pipeline_stage_combo_genome_spec(), persist=persist)


def default_stage_combo_genes() -> Dict[str, str]:
    """默认保守档：串行默认 + 窄搜索 + 仅回执。"""
    return {
        "combo_mode": "serial_default",
        "search_breadth": "narrow",
        "apply_scope": "receipt_only",
    }


def _receipt_path(tenant_id: str) -> Path:
    tid = "".join(
        c if c.isalnum() or c in "._-" else "_"
        for c in ((tenant_id or "default").strip() or "default")
    )[:64]
    return (
        Path(get_aiplat_home()) / "digital_human" / "stage_combo_genes" / f"{tid}.json"
    )


def write_stage_combo_gene_receipt(
    *,
    genes: Dict[str, Any],
    tenant_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入阶段组合回执（不改 Pipeline / 全局路由）。

    Args:
        genes: 等位基因。
        tenant_id: 租户。
        proposal_id: 提案 id。
    """
    tid = (tenant_id or "default").strip() or "default"
    clean = default_stage_combo_genes()
    if str(genes.get("combo_mode") or "") in COMBO_MODES:
        clean["combo_mode"] = str(genes["combo_mode"])
    if str(genes.get("search_breadth") or "") in SEARCH_BREADTHS:
        clean["search_breadth"] = str(genes["search_breadth"])
    if str(genes.get("apply_scope") or "") in APPLY_SCOPES:
        clean["apply_scope"] = str(genes["apply_scope"])
    else:
        clean["apply_scope"] = "receipt_only"
    row = {
        "schema": "aiplat.dh_stage_combo_genes.v1",
        "genome_id": PIPELINE_STAGE_COMBO_GENOME_ID,
        "domain_id": "D.exec",
        "tenant_id": tid,
        "genes": clean,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": (
            "receipt only; does not rewrite PipelineStageConfig "
            "or touch global SkillRouter"
        ),
    }
    path = _receipt_path(tid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def load_stage_combo_gene_receipt(*, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """读取阶段组合回执。

    Args:
        tenant_id: 租户。
    """
    path = _receipt_path(tenant_id or "default")
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("stage combo genes unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def void_stage_combo_gene_receipt(*, tenant_id: str = "", reason: str = "") -> Dict[str, Any]:
    """作废阶段组合回执。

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


def propose_pipeline_stage_combo_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 stage_combo_genome 待批。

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
    if not get_genome(PIPELINE_STAGE_COMBO_GENOME_ID).get("ok"):
        register_pipeline_stage_combo_genome(persist=True)

    for row in list_evolution_proposals(kind="stage_combo_genome", limit=80):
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

    g = dict(genes or default_stage_combo_genes())
    if str(g.get("apply_scope") or "") not in APPLY_SCOPES:
        g["apply_scope"] = "receipt_only"
    return create_evolution_proposal(
        kind="stage_combo_genome",
        title=f"阶段组合：{g.get('combo_mode')}/{g.get('search_breadth')}",
        summary=(
            "登记 pipeline.stage_combo.v1 沙箱回执档；"
            "批准只写回执，不改 Pipeline 配置、不触全局路由。"
        ),
        payload={
            "genome_id": PIPELINE_STAGE_COMBO_GENOME_ID,
            "domain_id": "D.exec",
            "genes": g,
            "sandbox_only": True,
            "fingerprint": (
                f"stage_combo:{tid}:{g.get('combo_mode')}:"
                f"{g.get('search_breadth')}:{g.get('apply_scope')}"
            ),
            "guidance": "同意→写 stage_combo_genes 回执；拒绝→丢弃；GA 仍离线",
        },
        tenant_id=tid,
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )
