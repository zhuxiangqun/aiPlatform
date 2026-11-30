"""评测补测策略基因座 eval.retest_policy.v1（D.eval）。

非目标：不自动改 runs_eval 生产门禁；不把补测当 claim；不宣称 E5。
批准后仅写租户回执，供 remediation_plan 排序对照。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.eval_genome")

EVAL_RETEST_POLICY_GENOME_ID = "eval.retest_policy.v1"

FILL_PRIORITIES = ("inventory_order", "capability_gap", "holdout_first")
CANDIDATE_MODES = ("draft_only", "propose_pack")
AUTO_APPLY_FILL = ("never", "dry_run_ok")


def eval_retest_policy_genome_spec() -> Dict[str, Any]:
    """返回评测补测策略 Genome 契约。

    Returns:
        可 register_genome 的字典。
    """
    return {
        "genome_id": EVAL_RETEST_POLICY_GENOME_ID,
        "domain_id": "D.eval",
        "target": "eval.retest_priority_policy",
        "representation": "discrete",
        "fields": [
            {"name": "fill_priority", "type": "enum", "values": list(FILL_PRIORITIES)},
            {"name": "candidate_mode", "type": "enum", "values": list(CANDIDATE_MODES)},
            {"name": "auto_apply_fill", "type": "enum", "values": list(AUTO_APPLY_FILL)},
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "must_not_auto_change_runs_eval_gates",
            "claim_eligible_remains_false_on_fill",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "eval.coverage.v1",
        "rollback": "versioned_config",
        "risk_class": "low",
        "mutable": True,
        "pilot": False,
        "eval_genome": True,
    }


def register_eval_retest_policy_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 eval.retest_policy.v1。

    Args:
        persist: 是否落盘。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(eval_retest_policy_genome_spec(), persist=persist)


def default_eval_retest_genes() -> Dict[str, str]:
    """评测默认保守档：库存序 + 仅草稿 + 永不自动 apply。"""
    return {
        "fill_priority": "inventory_order",
        "candidate_mode": "draft_only",
        "auto_apply_fill": "never",
    }


def _receipt_path(tenant_id: str) -> Path:
    tid = "".join(
        c if c.isalnum() or c in "._-" else "_"
        for c in ((tenant_id or "default").strip() or "default")
    )[:64]
    return Path(get_aiplat_home()) / "digital_human" / "eval_retest_genes" / f"{tid}.json"


def write_eval_retest_gene_receipt(
    *,
    genes: Dict[str, Any],
    tenant_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入评测补测策略回执。

    Args:
        genes: 等位基因。
        tenant_id: 租户。
        proposal_id: 提案 id。
    """
    tid = (tenant_id or "default").strip() or "default"
    clean = default_eval_retest_genes()
    if str(genes.get("fill_priority") or "") in FILL_PRIORITIES:
        clean["fill_priority"] = str(genes["fill_priority"])
    if str(genes.get("candidate_mode") or "") in CANDIDATE_MODES:
        clean["candidate_mode"] = str(genes["candidate_mode"])
    if str(genes.get("auto_apply_fill") or "") in AUTO_APPLY_FILL:
        clean["auto_apply_fill"] = str(genes["auto_apply_fill"])
    row = {
        "schema": "aiplat.dh_eval_retest_genes.v1",
        "genome_id": EVAL_RETEST_POLICY_GENOME_ID,
        "domain_id": "D.eval",
        "tenant_id": tid,
        "genes": clean,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "claim_eligible": False,
        "note": "receipt only; does not change runs_eval gates or claim eligibility",
    }
    path = _receipt_path(tid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def load_eval_retest_gene_receipt(*, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """读取评测补测策略回执。

    Args:
        tenant_id: 租户。
    """
    path = _receipt_path(tenant_id or "default")
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("eval retest genes unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def void_eval_retest_gene_receipt(*, tenant_id: str = "", reason: str = "") -> Dict[str, Any]:
    """作废评测补测策略回执。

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


def propose_eval_retest_policy_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 eval_genome 待批。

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
    if not get_genome(EVAL_RETEST_POLICY_GENOME_ID).get("ok"):
        register_eval_retest_policy_genome(persist=True)

    for row in list_evolution_proposals(kind="eval_genome", limit=80):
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

    g = dict(genes or default_eval_retest_genes())
    return create_evolution_proposal(
        kind="eval_genome",
        title=f"评测补测策略：{g.get('fill_priority')}",
        summary=(
            "登记 eval.retest_policy.v1 回执档；"
            "批准只写补测优先级，不改 runs_eval 门禁、不宣称 claim。"
        ),
        payload={
            "genome_id": EVAL_RETEST_POLICY_GENOME_ID,
            "domain_id": "D.eval",
            "genes": g,
            "fingerprint": (
                f"eval:{tid}:{g.get('fill_priority')}:{g.get('auto_apply_fill')}"
            ),
            "guidance": "同意→写 eval_retest_genes 回执；拒绝→丢弃",
        },
        tenant_id=tid,
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )


def reorder_missing_ids_for_fill_priority(
    missing_ids: Optional[List[str]],
    *,
    fill_priority: str = "inventory_order",
) -> List[str]:
    """按 fill_priority 重排缺失能力 id。

    Args:
        missing_ids: 缺失 id。
        fill_priority: 策略档。
    """
    ids = [str(x).strip() for x in (missing_ids or []) if str(x).strip()]
    if not ids:
        return []
    policy = (fill_priority or "inventory_order").strip()
    if policy == "inventory_order":
        return ids[:40]
    if policy == "capability_gap":
        def _gap_key(s: str) -> tuple:
            low = s.lower()
            hit = 0 if any(k in low for k in ("gap", "miss", "cap", "cover")) else 1
            return (hit, s)

        return sorted(ids, key=_gap_key)[:40]
    if policy == "holdout_first":
        def _ho_key(s: str) -> tuple:
            low = s.lower()
            hit = 0 if "holdout" in low or "ho_" in low else 1
            return (hit, s)

        return sorted(ids, key=_ho_key)[:40]
    return ids[:40]
