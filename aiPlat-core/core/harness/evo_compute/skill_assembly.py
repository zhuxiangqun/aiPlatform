"""跨生命体技能装配描述 skill_assembly.v1（器官清单 + 基因引用）。

非目标：不执行装配热更新；不改生产选模；不宣称 E5。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from core.harness.knowledge.domain_router import DomainRouter


SKILL_ASSEMBLY_SCHEMA = "aiplat.skill_assembly.v1"
_GATES = frozenset(
    {"HUMAN_GATE", "dual_bind", "canary", "sealed", "receipt", "none"}
)


def _resolve_tenant_id(tenant_id: str = "") -> str:
    """租户空串回落 DomainRouter.default_tenant()（禁止字面量 default）。

    Args:
        tenant_id: 调用方传入租户；空则 SSOT 默认。
    """
    return (tenant_id or "").strip() or DomainRouter.default_tenant()


def build_skill_assembly(
    *,
    lifeform_id: str,
    domain_id: str,
    organs: Optional[Sequence[Dict[str, Any]]] = None,
    genes_ref: Optional[str] = None,
    evaluation_ref: str = "",
    gate: str = "HUMAN_GATE",
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """构建可导出的技能装配描述。

    Args:
        lifeform_id: 稳定生命体 id（非 session）。
        domain_id: 系统进化域 ``D.*``。
        organs: 器官列表，项含 organ_id / kind / version（可选）。
        genes_ref: 已登记 genome_id；无基因则 None。
        evaluation_ref: holdout / goal_id / suite 引用。
        gate: HUMAN_GATE|dual_bind|canary|sealed|receipt|none。
        extra: 附加只读元数据。
    """
    lid = (lifeform_id or "").strip()
    did = (domain_id or "").strip()
    g = (gate or "HUMAN_GATE").strip() or "HUMAN_GATE"
    if g not in _GATES:
        g = "HUMAN_GATE"
    organ_rows: List[Dict[str, Any]] = []
    for item in organs or ():
        if not isinstance(item, dict):
            continue
        oid = str(item.get("organ_id") or item.get("id") or "").strip()
        if not oid:
            continue
        organ_rows.append(
            {
                "organ_id": oid,
                "kind": str(item.get("kind") or "module").strip() or "module",
                "version": str(item.get("version") or "").strip(),
            }
        )
    out: Dict[str, Any] = {
        "schema": SKILL_ASSEMBLY_SCHEMA,
        "lifeform_id": lid,
        "domain_id": did,
        "organs": organ_rows,
        "genes_ref": (genes_ref or "").strip() or None,
        "evaluation_ref": (evaluation_ref or "").strip(),
        "gate": g,
        "honesty_locks": {
            "e5_claimed": False,
            "certified": False,
            "production_model_changed": False,
            "production_write": False,
        },
        "ok": bool(lid and did),
        "evolvable": bool((genes_ref or "").strip()),
        "note": "organs shared; personalization = assembly + registered genes only",
    }
    if not lid:
        out["error"] = "lifeform_id_required"
    elif not did:
        out["error"] = "domain_id_required"
    if extra and isinstance(extra, dict):
        out["extra"] = {k: extra[k] for k in list(extra)[:20]}
    return out


def build_consultant_skill_assembly(
    *,
    tenant_id: str = "",
    genes_ref: str = "consultant.persona.v1",
) -> Dict[str, Any]:
    """顾问实例默认器官包 + 人格基因引用。

    Args:
        tenant_id: 租户（写入 lifeform_id）。
        genes_ref: 默认 consultant.persona.v1。
    """
    tid = _resolve_tenant_id(tenant_id)
    return build_skill_assembly(
        lifeform_id=f"consultant:{tid}",
        domain_id="D.interaction",
        organs=[
            {"organ_id": "platform_consultant", "kind": "agent", "version": "1.0.0"},
            {"organ_id": "habit_notes", "kind": "module", "version": ""},
            {"organ_id": "evolution_proposal_ledger", "kind": "module", "version": ""},
            {"organ_id": "sft_curation", "kind": "module", "version": ""},
        ],
        genes_ref=genes_ref,
        evaluation_ref="consultant.sft_quality.v1",
        gate="HUMAN_GATE",
        extra={"tenant_id": tid},
    )


def build_factory_agent_skill_assembly(
    *,
    agent_id: str,
    skill_ids: Optional[Sequence[str]] = None,
    genes_ref: Optional[str] = "factory.agent_profile.v1",
) -> Dict[str, Any]:
    """生成 Agent 默认装配导出（默认引用 factory.agent_profile.v1）。

    Args:
        agent_id: 生成物 agent id。
        skill_ids: 已挂技能名列表。
        genes_ref: factory 侧 genome；传空串可关闭 evolvable。
    """
    aid = (agent_id or "").strip()
    organs: List[Dict[str, Any]] = [
        {"organ_id": aid or "generated_agent", "kind": "agent", "version": ""},
    ]
    for sid in skill_ids or ():
        s = str(sid or "").strip()
        if s:
            organs.append({"organ_id": s, "kind": "skill", "version": ""})
    ref = None if genes_ref is None else str(genes_ref).strip() or None
    return build_skill_assembly(
        lifeform_id=f"factory_agent:{aid or 'unknown'}",
        domain_id="D.factory",
        organs=organs,
        genes_ref=ref,
        evaluation_ref="generated_artifact_wiring",
        gate="HUMAN_GATE" if ref else "receipt",
        extra={"agent_id": aid},
    )


def build_fde_skill_assembly(
    *,
    tenant_id: str = "",
    genes_ref: str = "fde.evidence_order.v1",
) -> Dict[str, Any]:
    """FDE 交付上下文默认器官包 + 证据顺序基因引用。

    Args:
        tenant_id: 租户（写入 lifeform_id）。
        genes_ref: 默认 fde.evidence_order.v1。
    """
    tid = _resolve_tenant_id(tenant_id)
    return build_skill_assembly(
        lifeform_id=f"fde:{tid}",
        domain_id="D.fde",
        organs=[
            {"organ_id": "delivery_plan", "kind": "module", "version": ""},
            {"organ_id": "evidence_ledger", "kind": "module", "version": ""},
            {"organ_id": "signoff_gate", "kind": "module", "version": ""},
        ],
        genes_ref=genes_ref,
        evaluation_ref="fde.evidence.v1",
        gate="HUMAN_GATE",
        extra={"tenant_id": tid, "note": "coverage≠accuracy"},
    )


def build_eval_skill_assembly(
    *,
    tenant_id: str = "",
    genes_ref: str = "eval.retest_policy.v1",
) -> Dict[str, Any]:
    """评测 Case Pack 默认器官包 + 补测策略基因引用。

    Args:
        tenant_id: 租户（写入 lifeform_id）。
        genes_ref: 默认 eval.retest_policy.v1。
    """
    tid = _resolve_tenant_id(tenant_id)
    return build_skill_assembly(
        lifeform_id=f"eval:{tid}",
        domain_id="D.eval",
        organs=[
            {"organ_id": "runs_eval", "kind": "module", "version": ""},
            {"organ_id": "case_pack_ops", "kind": "module", "version": ""},
            {"organ_id": "holdout_partition", "kind": "module", "version": ""},
        ],
        genes_ref=genes_ref,
        evaluation_ref="eval.coverage.v1",
        gate="HUMAN_GATE",
        extra={"tenant_id": tid, "claim_eligible_default": False},
    )


def build_context_skill_assembly(
    *,
    tenant_id: str = "",
    genes_ref: str = "context.layer_budget.v1",
) -> Dict[str, Any]:
    """上下文策略默认器官包 + 层预算基因引用（沙箱回执）。

    Args:
        tenant_id: 租户。
        genes_ref: 默认 context.layer_budget.v1。
    """
    tid = _resolve_tenant_id(tenant_id)
    return build_skill_assembly(
        lifeform_id=f"context:{tid}",
        domain_id="D.context",
        organs=[
            {"organ_id": "context_bus", "kind": "module", "version": ""},
            {"organ_id": "control_profile_layers", "kind": "module", "version": ""},
        ],
        genes_ref=genes_ref,
        evaluation_ref="context.bus_layer_success.v1",
        gate="HUMAN_GATE",
        extra={"tenant_id": tid, "sandbox_only": True},
    )


def build_memory_skill_assembly(
    *,
    tenant_id: str = "",
    genes_ref: str = "memory.compression_policy.v1",
) -> Dict[str, Any]:
    """记忆策略默认器官包 + 压缩策略基因引用（沙箱回执）。

    Args:
        tenant_id: 租户。
        genes_ref: 默认 memory.compression_policy.v1。
    """
    tid = _resolve_tenant_id(tenant_id)
    return build_skill_assembly(
        lifeform_id=f"memory:{tid}",
        domain_id="D.memory",
        organs=[
            {"organ_id": "memory_manager", "kind": "module", "version": ""},
            {"organ_id": "compression", "kind": "module", "version": ""},
        ],
        genes_ref=genes_ref,
        evaluation_ref="memory.compression_fitness.v1",
        gate="HUMAN_GATE",
        extra={"tenant_id": tid, "sandbox_only": True},
    )


def build_evolution_skill_assembly(
    *,
    tenant_id: str = "",
    genes_ref: str = "evo.budget_limits.v1",
) -> Dict[str, Any]:
    """进化代谢默认器官包 + 预算上限基因引用（草案回执）。

    Args:
        tenant_id: 租户。
        genes_ref: 默认 evo.budget_limits.v1。
    """
    tid = _resolve_tenant_id(tenant_id)
    return build_skill_assembly(
        lifeform_id=f"evolution:{tid}",
        domain_id="D.evolution",
        organs=[
            {"organ_id": "genome_registry", "kind": "module", "version": ""},
            {"organ_id": "budget", "kind": "module", "version": ""},
            {"organ_id": "human_gate", "kind": "module", "version": ""},
            {"organ_id": "sandbox", "kind": "module", "version": ""},
        ],
        genes_ref=genes_ref,
        evaluation_ref="evo.budget_headroom.v1",
        gate="HUMAN_GATE",
        extra={"tenant_id": tid, "sandbox_only": True},
    )


def build_exec_skill_assembly(
    *,
    tenant_id: str = "",
    genes_ref: str = "pipeline.stage_combo.v1",
) -> Dict[str, Any]:
    """执行域默认器官包 + 阶段组合基因引用（沙箱回执）。

    Args:
        tenant_id: 租户。
        genes_ref: 默认 pipeline.stage_combo.v1。
    """
    tid = _resolve_tenant_id(tenant_id)
    return build_skill_assembly(
        lifeform_id=f"exec:{tid}",
        domain_id="D.exec",
        organs=[
            {"organ_id": "pipeline_engine", "kind": "module", "version": ""},
            {"organ_id": "skill_router", "kind": "module", "version": ""},
            {"organ_id": "resilience_timeouts", "kind": "module", "version": ""},
        ],
        genes_ref=genes_ref,
        evaluation_ref="exec.stage_combo_replay.v1",
        gate="HUMAN_GATE",
        extra={"tenant_id": tid, "sandbox_only": True},
    )


def build_knowledge_skill_assembly(
    *,
    tenant_id: str = "",
    genes_ref: str = "retrieval.rrf_fusion.v1",
) -> Dict[str, Any]:
    """知识检索默认器官包 + RRF 融合基因引用（沙箱回执）。

    Args:
        tenant_id: 租户。
        genes_ref: 默认 retrieval.rrf_fusion.v1。
    """
    tid = _resolve_tenant_id(tenant_id)
    return build_skill_assembly(
        lifeform_id=f"knowledge:{tid}",
        domain_id="D.knowledge",
        organs=[
            {"organ_id": "graph_index", "kind": "module", "version": ""},
            {"organ_id": "wiki", "kind": "module", "version": ""},
            {"organ_id": "hybrid_retriever", "kind": "module", "version": ""},
            {"organ_id": "seci_engine", "kind": "module", "version": ""},
        ],
        genes_ref=genes_ref,
        evaluation_ref="knowledge.citation_hit_rate.v1",
        gate="HUMAN_GATE",
        extra={"tenant_id": tid, "sandbox_only": True},
    )
