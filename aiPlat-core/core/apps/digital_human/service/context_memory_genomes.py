"""上下文/记忆沙箱基因座（B4）：context.layer_budget.v1 + memory.compression_policy.v1。

非目标：不静默改 ControlProfile / ContextBus / 压缩默认；不改全局选模；不宣称 E5。
批准后仅写租户回执（sandbox receipt）；热路径不读回执改生产行为。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.context_memory_genomes")

CONTEXT_LAYER_BUDGET_GENOME_ID = "context.layer_budget.v1"
MEMORY_COMPRESSION_POLICY_GENOME_ID = "memory.compression_policy.v1"

LAYER_BUDGET_TIERS = ("slim", "balanced", "deep")
TRUNCATE_POLICIES = ("soft", "hard_cap")
APPLY_SCOPES = ("receipt_only", "sandbox_probe")

COMPRESSION_LEVELS = ("conservative", "balanced", "aggressive")
MEMORY_APPLY_SCOPES = ("receipt_only", "sandbox_probe")

# L7 对照档：符号建议（≠ 写入 ControlProfile.context_layers / compression_strictness）
CONTEXT_LAYER_BUDGET_COMPARE: Dict[str, Dict[str, Any]] = {
    "slim": {"suggested_context_layers": 2, "truncate": "soft"},
    "balanced": {"suggested_context_layers": 3, "truncate": "soft"},
    "deep": {"suggested_context_layers": 6, "truncate": "hard_cap"},
}
MEMORY_COMPRESSION_COMPARE: Dict[str, Dict[str, Any]] = {
    "conservative": {"suggested_compression_strictness": 1.2},
    "balanced": {"suggested_compression_strictness": 1.0},
    "aggressive": {"suggested_compression_strictness": 0.8},
}


def context_layer_budget_genome_spec() -> Dict[str, Any]:
    """返回上下文层预算 Genome 契约。

    Returns:
        可 register_genome 的字典。
    """
    return {
        "genome_id": CONTEXT_LAYER_BUDGET_GENOME_ID,
        "domain_id": "D.context",
        "target": "context.layer_budget_policy",
        "representation": "discrete",
        "fields": [
            {"name": "layer_budget_tier", "type": "enum", "values": list(LAYER_BUDGET_TIERS)},
            {"name": "truncate_policy", "type": "enum", "values": list(TRUNCATE_POLICIES)},
            {"name": "apply_scope", "type": "enum", "values": list(APPLY_SCOPES)},
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "must_not_rewrite_control_profile",
            "sandbox_default",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "context.bus_layer_success.v1",
        "rollback": "versioned_config",
        "risk_class": "low",
        "mutable": True,
        "pilot": False,
        "context_genome": True,
        "sandbox_only": True,
    }


def memory_compression_policy_genome_spec() -> Dict[str, Any]:
    """返回记忆压缩策略 Genome 契约。

    Returns:
        可 register_genome 的字典。
    """
    return {
        "genome_id": MEMORY_COMPRESSION_POLICY_GENOME_ID,
        "domain_id": "D.memory",
        "target": "memory.compression_policy",
        "representation": "discrete",
        "fields": [
            {
                "name": "compression_aggressiveness",
                "type": "enum",
                "values": list(COMPRESSION_LEVELS),
            },
            {
                "name": "apply_scope",
                "type": "enum",
                "values": list(MEMORY_APPLY_SCOPES),
            },
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "must_not_silent_default_compression_change",
            "sandbox_default",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "memory.compression_fitness.v1",
        "rollback": "versioned_config",
        "risk_class": "low",
        "mutable": True,
        "pilot": False,
        "memory_genome": True,
        "sandbox_only": True,
    }


def register_context_layer_budget_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 context.layer_budget.v1。

    Args:
        persist: 是否落盘。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(context_layer_budget_genome_spec(), persist=persist)


def register_memory_compression_policy_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 memory.compression_policy.v1。

    Args:
        persist: 是否落盘。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(memory_compression_policy_genome_spec(), persist=persist)


def default_context_genes() -> Dict[str, str]:
    """上下文默认保守档：slim + soft + 仅回执。"""
    return {
        "layer_budget_tier": "slim",
        "truncate_policy": "soft",
        "apply_scope": "receipt_only",
    }


def default_memory_genes() -> Dict[str, str]:
    """记忆默认保守档：conservative + 仅回执。"""
    return {
        "compression_aggressiveness": "conservative",
        "apply_scope": "receipt_only",
    }


def _receipt_path(kind: str, tenant_id: str) -> Path:
    tid = "".join(
        c if c.isalnum() or c in "._-" else "_"
        for c in ((tenant_id or "default").strip() or "default")
    )[:64]
    sub = "context_layer_genes" if kind == "context" else "memory_compression_genes"
    return Path(get_aiplat_home()) / "digital_human" / sub / f"{tid}.json"


def write_context_layer_gene_receipt(
    *,
    genes: Dict[str, Any],
    tenant_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入上下文层预算回执（不改 ControlProfile）。

    Args:
        genes: 等位基因。
        tenant_id: 租户。
        proposal_id: 提案 id。
    """
    tid = (tenant_id or "default").strip() or "default"
    clean = default_context_genes()
    if str(genes.get("layer_budget_tier") or "") in LAYER_BUDGET_TIERS:
        clean["layer_budget_tier"] = str(genes["layer_budget_tier"])
    if str(genes.get("truncate_policy") or "") in TRUNCATE_POLICIES:
        clean["truncate_policy"] = str(genes["truncate_policy"])
    if str(genes.get("apply_scope") or "") in APPLY_SCOPES:
        clean["apply_scope"] = str(genes["apply_scope"])
    row = {
        "schema": "aiplat.dh_context_layer_genes.v1",
        "genome_id": CONTEXT_LAYER_BUDGET_GENOME_ID,
        "domain_id": "D.context",
        "tenant_id": tid,
        "genes": clean,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "receipt only; does not rewrite ControlProfile or ContextBus",
    }
    path = _receipt_path("context", tid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def write_memory_compression_gene_receipt(
    *,
    genes: Dict[str, Any],
    tenant_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入记忆压缩策略回执（不改默认压缩）。

    Args:
        genes: 等位基因。
        tenant_id: 租户。
        proposal_id: 提案 id。
    """
    tid = (tenant_id or "default").strip() or "default"
    clean = default_memory_genes()
    if str(genes.get("compression_aggressiveness") or "") in COMPRESSION_LEVELS:
        clean["compression_aggressiveness"] = str(genes["compression_aggressiveness"])
    if str(genes.get("apply_scope") or "") in MEMORY_APPLY_SCOPES:
        clean["apply_scope"] = str(genes["apply_scope"])
    row = {
        "schema": "aiplat.dh_memory_compression_genes.v1",
        "genome_id": MEMORY_COMPRESSION_POLICY_GENOME_ID,
        "domain_id": "D.memory",
        "tenant_id": tid,
        "genes": clean,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "receipt only; does not change default compression policy",
    }
    path = _receipt_path("memory", tid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def load_context_layer_gene_receipt(*, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """读取上下文层预算回执。

    Args:
        tenant_id: 租户。
    """
    path = _receipt_path("context", tenant_id or "default")
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("context layer genes unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def load_memory_compression_gene_receipt(*, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """读取记忆压缩策略回执。

    Args:
        tenant_id: 租户。
    """
    path = _receipt_path("memory", tenant_id or "default")
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("memory compression genes unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def compare_context_layer_budget(layer_budget_tier: str) -> Dict[str, Any]:
    """将 layer_budget_tier 映射为对照建议（只读；不写 ControlProfile）。

    Args:
        layer_budget_tier: slim / balanced / deep。

    Returns:
        对照建议字典；未知档回落 slim。
    """
    key = str(layer_budget_tier or "").strip()
    if key not in CONTEXT_LAYER_BUDGET_COMPARE:
        key = "slim"
    return dict(CONTEXT_LAYER_BUDGET_COMPARE[key])


def compare_memory_compression(compression_aggressiveness: str) -> Dict[str, Any]:
    """将 compression_aggressiveness 映射为对照建议（只读；不改默认压缩）。

    Args:
        compression_aggressiveness: conservative / balanced / aggressive。

    Returns:
        对照建议字典；未知档回落 conservative。
    """
    key = str(compression_aggressiveness or "").strip()
    if key not in MEMORY_COMPRESSION_COMPARE:
        key = "conservative"
    return dict(MEMORY_COMPRESSION_COMPARE[key])


def _active_context_memory_profile_snapshot() -> Dict[str, Any]:
    """只读快照当前 ControlProfile 上下文/压缩字段（不改写）。"""
    try:
        from core.harness.meta.profile_registry import get_active_profile

        profile = get_active_profile()
        return {
            "context_layers": int(getattr(profile, "context_layers", 3) or 3),
            "compression_strictness": float(
                getattr(profile, "compression_strictness", 1.0) or 1.0
            ),
        }
    except Exception:
        logger.debug("active ControlProfile context/memory snapshot failed", exc_info=True)
        return {"context_layers": None, "compression_strictness": None}


def probe_context_receipt_compare(*, tenant_id: str = "") -> Dict[str, Any]:
    """L7：读上下文层预算回执 → 对照建议（只读；禁改 ControlProfile / ContextBus）。

    Args:
        tenant_id: 租户。

    Returns:
        compare 草稿 + 诚实锁；applied / control_profile_touched 恒 false。
    """
    from core.harness.evo_compute.genome_registry import get_genome
    from core.harness.knowledge.domain_router import DomainRouter

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    registered = bool(get_genome(CONTEXT_LAYER_BUDGET_GENOME_ID).get("ok"))
    receipt = load_context_layer_gene_receipt(tenant_id=tid)
    genes: Dict[str, Any] = {}
    if isinstance(receipt, dict) and isinstance(receipt.get("genes"), dict):
        genes = dict(receipt.get("genes") or {})
    tier = str(genes.get("layer_budget_tier") or "slim")
    if tier not in LAYER_BUDGET_TIERS:
        tier = "slim"
    compare_hint = compare_context_layer_budget(tier)
    active = _active_context_memory_profile_snapshot()
    eligible = bool(genes) or registered
    compare = {
        "schema": "aiplat.context_receipt_compare.v1",
        "status": "draft" if eligible else "unavailable",
        "genome_id": CONTEXT_LAYER_BUDGET_GENOME_ID,
        "layer_budget_tier": tier,
        "truncate_policy": genes.get("truncate_policy"),
        "apply_scope": genes.get("apply_scope"),
        "compare_hint": compare_hint,
        "active_control_profile": {
            "context_layers": active.get("context_layers"),
        },
        "genes_snapshot": genes,
        "applied": False,
        "hot_path_changed": False,
        "control_profile_touched": False,
        "context_bus_touched": False,
        "best_model_touched": False,
        "note": (
            "L7 只读对照：回执 layer_budget_tier→建议层数；"
            "不写 ControlProfile.context_layers；不改 ContextBus"
        ),
    }
    return {
        "ok": True,
        "tenant_id": tid,
        "registered": registered,
        "has_receipt": bool(isinstance(receipt, dict)),
        "eligible": eligible,
        "compare": compare,
        "production_write": False,
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "L7 context receipt compare probe; read-only",
    }


def probe_memory_receipt_compare(*, tenant_id: str = "") -> Dict[str, Any]:
    """L7：读记忆压缩回执 → 对照建议（只读；禁改默认压缩 / ControlProfile）。

    Args:
        tenant_id: 租户。

    Returns:
        compare 草稿 + 诚实锁；applied / control_profile_touched 恒 false。
    """
    from core.harness.evo_compute.genome_registry import get_genome
    from core.harness.knowledge.domain_router import DomainRouter

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    registered = bool(get_genome(MEMORY_COMPRESSION_POLICY_GENOME_ID).get("ok"))
    receipt = load_memory_compression_gene_receipt(tenant_id=tid)
    genes: Dict[str, Any] = {}
    if isinstance(receipt, dict) and isinstance(receipt.get("genes"), dict):
        genes = dict(receipt.get("genes") or {})
    level = str(genes.get("compression_aggressiveness") or "conservative")
    if level not in COMPRESSION_LEVELS:
        level = "conservative"
    compare_hint = compare_memory_compression(level)
    active = _active_context_memory_profile_snapshot()
    eligible = bool(genes) or registered
    compare = {
        "schema": "aiplat.memory_receipt_compare.v1",
        "status": "draft" if eligible else "unavailable",
        "genome_id": MEMORY_COMPRESSION_POLICY_GENOME_ID,
        "compression_aggressiveness": level,
        "apply_scope": genes.get("apply_scope"),
        "compare_hint": compare_hint,
        "active_control_profile": {
            "compression_strictness": active.get("compression_strictness"),
        },
        "genes_snapshot": genes,
        "applied": False,
        "hot_path_changed": False,
        "control_profile_touched": False,
        "default_compression_touched": False,
        "best_model_touched": False,
        "note": (
            "L7 只读对照：回执 compression_aggressiveness→建议严格度；"
            "不写 ControlProfile.compression_strictness；不改默认压缩"
        ),
    }
    return {
        "ok": True,
        "tenant_id": tid,
        "registered": registered,
        "has_receipt": bool(isinstance(receipt, dict)),
        "eligible": eligible,
        "compare": compare,
        "production_write": False,
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "L7 memory receipt compare probe; read-only",
    }


def probe_l7_context_memory_receipt_compare(*, tenant_id: str = "") -> Dict[str, Any]:
    """L7：合并上下文+记忆回执对照探针（只读；禁热改）。

    Args:
        tenant_id: 租户。

    Returns:
        context/memory 两项对照 + 诚实锁。
    """
    from core.harness.knowledge.domain_router import DomainRouter

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    ctx = probe_context_receipt_compare(tenant_id=tid)
    mem = probe_memory_receipt_compare(tenant_id=tid)
    items: List[Dict[str, Any]] = [ctx, mem]
    return {
        "ok": True,
        "tenant_id": tid,
        "items": items,
        "eligible": any(bool(i.get("eligible")) for i in items),
        "has_any_receipt": any(bool(i.get("has_receipt")) for i in items),
        "production_write": False,
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "control_profile_touched": False,
        "note": "L7 context+memory receipt compare; read-only bundle",
    }


def void_context_layer_gene_receipt(*, tenant_id: str = "", reason: str = "") -> Dict[str, Any]:
    """作废上下文层预算回执。

    Args:
        tenant_id: 租户。
        reason: 原因。
    """
    path = _receipt_path("context", tenant_id or "default")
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


def void_memory_compression_gene_receipt(
    *, tenant_id: str = "", reason: str = ""
) -> Dict[str, Any]:
    """作废记忆压缩策略回执。

    Args:
        tenant_id: 租户。
        reason: 原因。
    """
    path = _receipt_path("memory", tenant_id or "default")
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


def propose_context_layer_budget_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 context_genome 待批。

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
    if not get_genome(CONTEXT_LAYER_BUDGET_GENOME_ID).get("ok"):
        register_context_layer_budget_genome(persist=True)

    for row in list_evolution_proposals(kind="context_genome", limit=80):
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

    g = dict(genes or default_context_genes())
    return create_evolution_proposal(
        kind="context_genome",
        title=f"上下文层预算：{g.get('layer_budget_tier')}",
        summary=(
            "登记 context.layer_budget.v1 沙箱回执档；"
            "批准只写回执，不改 ControlProfile / ContextBus。"
        ),
        payload={
            "genome_id": CONTEXT_LAYER_BUDGET_GENOME_ID,
            "domain_id": "D.context",
            "genes": g,
            "sandbox_only": True,
            "fingerprint": (
                f"ctx:{tid}:{g.get('layer_budget_tier')}:{g.get('apply_scope')}"
            ),
            "guidance": "同意→写 context_layer_genes 回执；拒绝→丢弃",
        },
        tenant_id=tid,
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )


def propose_memory_compression_policy_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 memory_genome 待批。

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
    if not get_genome(MEMORY_COMPRESSION_POLICY_GENOME_ID).get("ok"):
        register_memory_compression_policy_genome(persist=True)

    for row in list_evolution_proposals(kind="memory_genome", limit=80):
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

    g = dict(genes or default_memory_genes())
    return create_evolution_proposal(
        kind="memory_genome",
        title=f"记忆压缩策略：{g.get('compression_aggressiveness')}",
        summary=(
            "登记 memory.compression_policy.v1 沙箱回执档；"
            "批准只写回执，不静默改默认压缩策略。"
        ),
        payload={
            "genome_id": MEMORY_COMPRESSION_POLICY_GENOME_ID,
            "domain_id": "D.memory",
            "genes": g,
            "sandbox_only": True,
            "fingerprint": (
                f"mem:{tid}:{g.get('compression_aggressiveness')}:{g.get('apply_scope')}"
            ),
            "guidance": "同意→写 memory_compression_genes 回执；拒绝→丢弃",
        },
        tenant_id=tid,
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )
