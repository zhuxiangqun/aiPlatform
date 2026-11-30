"""FDE 证据补齐顺序基因座 fde.evidence_order.v1（D.fde）。

非目标：不自动改交付计划 status；不代点部署；不把完成度当 accuracy；不宣称 E5。
批准后仅写租户回执，供 completion_plan 排序对照。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.fde_genome")

FDE_EVIDENCE_ORDER_GENOME_ID = "fde.evidence_order.v1"

ORDER_POLICIES = ("phase_skeleton", "coverage_gap_first", "risk_first")
CHECKLIST_STRICTNESS = ("advisory", "require_human_tick")
SIGNOFF_GATES = ("manual_only", "receipt_ok")


def fde_evidence_order_genome_spec() -> Dict[str, Any]:
    """返回 FDE 证据顺序 Genome 契约。

    Returns:
        可 register_genome 的字典。
    """
    return {
        "genome_id": FDE_EVIDENCE_ORDER_GENOME_ID,
        "domain_id": "D.fde",
        "target": "fde.evidence_completion_order",
        "representation": "discrete",
        "fields": [
            {"name": "order_policy", "type": "enum", "values": list(ORDER_POLICIES)},
            {
                "name": "checklist_strictness",
                "type": "enum",
                "values": list(CHECKLIST_STRICTNESS),
            },
            {"name": "signoff_gate", "type": "enum", "values": list(SIGNOFF_GATES)},
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "must_not_auto_deploy",
            "must_not_treat_coverage_as_accuracy",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "fde.evidence.v1",
        "rollback": "versioned_config",
        "risk_class": "low",
        "mutable": True,
        "pilot": False,
        "fde_genome": True,
    }


def register_fde_evidence_order_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 fde.evidence_order.v1。

    Args:
        persist: 是否落盘。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(fde_evidence_order_genome_spec(), persist=persist)


def default_fde_evidence_genes() -> Dict[str, str]:
    """FDE 默认保守档：骨架序 + 人工勾选 + 仅手签。"""
    return {
        "order_policy": "phase_skeleton",
        "checklist_strictness": "require_human_tick",
        "signoff_gate": "manual_only",
    }


def _receipt_path(tenant_id: str) -> Path:
    tid = "".join(
        c if c.isalnum() or c in "._-" else "_"
        for c in ((tenant_id or "default").strip() or "default")
    )[:64]
    return Path(get_aiplat_home()) / "digital_human" / "fde_evidence_genes" / f"{tid}.json"


def write_fde_evidence_gene_receipt(
    *,
    genes: Dict[str, Any],
    tenant_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入 FDE 证据顺序回执。

    Args:
        genes: 等位基因。
        tenant_id: 租户。
        proposal_id: 提案 id。
    """
    tid = (tenant_id or "default").strip() or "default"
    clean = default_fde_evidence_genes()
    if str(genes.get("order_policy") or "") in ORDER_POLICIES:
        clean["order_policy"] = str(genes["order_policy"])
    if str(genes.get("checklist_strictness") or "") in CHECKLIST_STRICTNESS:
        clean["checklist_strictness"] = str(genes["checklist_strictness"])
    if str(genes.get("signoff_gate") or "") in SIGNOFF_GATES:
        clean["signoff_gate"] = str(genes["signoff_gate"])
    row = {
        "schema": "aiplat.dh_fde_evidence_genes.v1",
        "genome_id": FDE_EVIDENCE_ORDER_GENOME_ID,
        "domain_id": "D.fde",
        "tenant_id": tid,
        "genes": clean,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "note": "receipt only; does not auto-advance delivery plan or deploy",
    }
    path = _receipt_path(tid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def load_fde_evidence_gene_receipt(*, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """读取 FDE 证据顺序回执。

    Args:
        tenant_id: 租户。
    """
    path = _receipt_path(tenant_id or "default")
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("fde evidence genes unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def void_fde_evidence_gene_receipt(*, tenant_id: str = "", reason: str = "") -> Dict[str, Any]:
    """作废 FDE 证据顺序回执。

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


def propose_fde_evidence_order_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 fde_genome 待批。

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
    if not get_genome(FDE_EVIDENCE_ORDER_GENOME_ID).get("ok"):
        register_fde_evidence_order_genome(persist=True)

    for row in list_evolution_proposals(kind="fde_genome", limit=80):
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

    g = dict(genes or default_fde_evidence_genes())
    return create_evolution_proposal(
        kind="fde_genome",
        title=f"FDE 证据顺序：{g.get('order_policy')}",
        summary=(
            "登记 fde.evidence_order.v1 回执档；"
            "批准只写补齐顺序策略，不自动改交付计划、不代点部署。"
        ),
        payload={
            "genome_id": FDE_EVIDENCE_ORDER_GENOME_ID,
            "domain_id": "D.fde",
            "genes": g,
            "fingerprint": (
                f"fde:{tid}:{g.get('order_policy')}:{g.get('checklist_strictness')}"
            ),
            "guidance": "同意→写 fde_evidence_genes 回执；拒绝→丢弃",
        },
        tenant_id=tid,
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )


def reorder_missing_ids_for_policy(
    missing_ids: Optional[List[str]],
    *,
    order_policy: str = "phase_skeleton",
) -> List[str]:
    """按 order_policy 重排缺失 step id（启发式；骨架序=保持输入）。

    Args:
        missing_ids: 缺失 id。
        order_policy: 策略档。
    """
    ids = [str(x).strip() for x in (missing_ids or []) if str(x).strip()]
    if not ids:
        return []
    policy = (order_policy or "phase_skeleton").strip()
    if policy == "phase_skeleton":
        return ids[:40]
    if policy == "coverage_gap_first":
        # 短 id / 含 gap|miss|cover 的靠前（启发式，非准确度）
        def _gap_key(s: str) -> tuple:
            low = s.lower()
            hit = 0 if any(k in low for k in ("gap", "miss", "cover", "证据")) else 1
            return (hit, len(s), s)

        return sorted(ids, key=_gap_key)[:40]
    if policy == "risk_first":
        def _risk_key(s: str) -> tuple:
            low = s.lower()
            hit = 0 if any(k in low for k in ("risk", "p0", "blocker", "签收", "sign")) else 1
            return (hit, s)

        return sorted(ids, key=_risk_key)[:40]
    return ids[:40]
