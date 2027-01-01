"""Evo 候选 ↔ SkillRouter Canary 桥（生产加深 D3）。

默认使用**进程内本地** SkillRouter（沙箱），不触达全局单例。
``use_global_router=True`` 时才接全局路由器，并标记 ``production_write=true``。
非目标：不宣称 G1/E2 完成；状态机与 Platform Skill 灰度对齐为最小切片。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.harness.evo_compute.status import advance_candidate_status


def _honesty(*, production_write: bool = False) -> Dict[str, Any]:
    return {
        "g1_foundation": True,
        "g1_complete": False,
        "g3_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": bool(production_write),
    }


def _resolve_router(
    *,
    router: Optional[Any] = None,
    use_global_router: bool = False,
) -> tuple:
    """解析路由器与是否生产写。

    Returns:
        (router, production_write, source)
    """
    # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）。
    # 延迟导入避免 facade→evo_compute_suite→canary_bridge 环。
    from core.api.core_facade import SkillRouter, get_skill_router

    if router is not None:
        return router, False, "injected"
    if use_global_router:
        return get_skill_router(), True, "global"
    return SkillRouter(), False, "sandbox_local"


def request_evo_canary_cutover(
    *,
    candidate_id: str,
    skill_name: str,
    version: str = "evo-cand",
    rollout_percentage: int = 5,
    actor: str = "evo-canary",
    evidence_ref: str = "d3-canary",
    from_status: str = "approved",
    router: Optional[Any] = None,
    use_global_router: bool = False,
    canary_tenants: Optional[List[str]] = None,
    approval_expires_at: int = 0,
    e5_claimed: bool = False,
    production_auth_id: str = "",
) -> Dict[str, Any]:
    """申请 Canary：注册 Skill 灰度 + 候选 ``approved→canary``。

    Args:
        candidate_id: 候选 id。
        skill_name: Skill 名（路由键）。
        version: 灰度版本标签。
        rollout_percentage: 灰度百分比。
        actor: 操作者。
        evidence_ref: 证据前缀。
        from_status: 起始状态（须可迁至 canary，默认 approved）。
        router: 可选注入路由器。
        use_global_router: 是否用全局 SkillRouter（生产写）。
        canary_tenants: 金丝雀租户。
        approval_expires_at: 人批时效（生产写路径校验）。
        e5_claimed: 若 true 一律拒绝（Neg-E5）。
        production_auth_id: 生产写授权 id（全局路由 MUST；Neg-PW）。
    """
    cid = str(candidate_id or "").strip()
    skill = str(skill_name or "").strip()
    if not cid or not skill:
        return {
            "ok": False,
            "error": "candidate_id_and_skill_required",
            "cutover": False,
            **_honesty(),
        }
    if e5_claimed:
        return {
            "ok": False,
            "error": "evo.e5_claim_forbidden",
            "cutover": False,
            **_honesty(),
        }
    rtr, prod_write, src = _resolve_router(router=router, use_global_router=use_global_router)
    # 生产写路径：冻结窗（EV18）+ 人批（Neg-HG）+ 授权记录（Neg-PW / EV12）
    if prod_write:
        try:
            from core.apps.digital_human.service.evolution_freeze import (
                assert_production_write_not_frozen,
            )
            from core.apps.digital_human.service.evolution_experiments import (
                assert_production_express_allowed,
            )
            from core.apps.digital_human.service.evolution_production_auth import (
                assert_production_write_authorized,
            )

            fr = assert_production_write_not_frozen()
            if not fr.get("ok"):
                return {
                    "ok": False,
                    "error": fr.get("code") or "evo.freeze_active",
                    "reason": fr.get("reason"),
                    "cutover": False,
                    "router_source": src,
                    **_honesty(production_write=False),
                }
            gate = assert_production_express_allowed(
                status=str(from_status or "approved").upper(),
                approval_expires_at=int(approval_expires_at or 0),
                e5_claimed=False,
            )
            if not gate.get("ok"):
                return {
                    "ok": False,
                    "error": gate.get("code") or "evo.human_gate_required",
                    "reason": gate.get("reason"),
                    "cutover": False,
                    "router_source": src,
                    **_honesty(production_write=False),
                }
            pw = assert_production_write_authorized(
                auth_id=str(production_auth_id or ""),
                scope="canary_global_router",
                candidate_id=cid,
                skill_name=skill,
            )
            if not pw.get("ok"):
                return {
                    "ok": False,
                    "error": pw.get("code") or "evo.production_write_denied",
                    "reason": pw.get("reason"),
                    "cutover": False,
                    "router_source": src,
                    **_honesty(production_write=False),
                }
        except Exception as e:
            return {
                "ok": False,
                "error": "evo.production_write_denied",
                "reason": f"gate_check_failed:{e}",
                "cutover": False,
                **_honesty(production_write=False),
            }
    pct = max(0, min(100, int(rollout_percentage)))
    ver = str(version or "evo-cand").strip() or "evo-cand"
    rtr.register_version(
        skill,
        ver,
        rollout_percentage=pct,
        canary_tenants=list(canary_tenants or []),
        shadow_mode=False,
        auto_rollback={"metric": "error_rate", "threshold": 0.05, "window_minutes": 10},
    )
    step = advance_candidate_status(
        candidate_id=cid,
        from_status=from_status,
        to_status="canary",
        actor=str(actor or "evo-canary"),
        evidence_ref=f"{evidence_ref}:cutover",
    )
    if not step.get("ok"):
        # 状态机失败则撤回刚注册的灰度，避免悬挂
        rtr.remove_version(skill)
        return {
            "ok": False,
            "error": step.get("error") or "status_transition_failed",
            "status_step": step,
            "cutover": False,
            "router_source": src,
            **_honesty(production_write=prod_write),
        }
    return {
        "ok": True,
        "candidate_id": cid,
        "skill_name": skill,
        "version": ver,
        "rollout_percentage": pct,
        "status": "canary",
        "status_step": step,
        "cutover": True,
        "router_source": src,
        "note": "canary cutover registered; sandbox unless use_global_router"
        if not prod_write
        else "canary cutover on global SkillRouter",
        **_honesty(production_write=prod_write),
    }


def observe_evo_canary(
    *,
    skill_name: str = "",
    router: Optional[Any] = None,
    use_global_router: bool = False,
) -> Dict[str, Any]:
    """观察 Canary rollout 状态（只读摘要）。

    Args:
        skill_name: 可选过滤 Skill。
        router: 可选注入。
        use_global_router: 是否用全局路由器。
    """
    rtr, prod_write, src = _resolve_router(router=router, use_global_router=use_global_router)
    rows = rtr.get_rollout_status()
    skill = str(skill_name or "").strip()
    if skill:
        # SkillRouter.get_rollout_status 行键为 ``skill``（非 skill_name）
        rows = [
            r
            for r in rows
            if str(r.get("skill") or r.get("skill_name") or "") == skill
        ]
    return {
        "ok": True,
        "available": True,
        "rows": rows,
        "count": len(rows),
        "skill_filter": skill or None,
        "router_source": src,
        "cutover": False,
        "note": "observe-only canary rollout rows",
        **_honesty(production_write=prod_write),
    }


def rollback_evo_canary(
    *,
    candidate_id: str,
    skill_name: str,
    actor: str = "evo-canary",
    evidence_ref: str = "d3-canary",
    from_status: str = "canary",
    router: Optional[Any] = None,
    use_global_router: bool = False,
    force_remove: bool = True,
) -> Dict[str, Any]:
    """回滚 Canary：移除 Skill 灰度 + 候选 ``canary→rolled_back``。

    Args:
        candidate_id: 候选 id。
        skill_name: Skill 名。
        actor: 操作者。
        evidence_ref: 证据前缀。
        from_status: 当前状态。
        router: 可选注入。
        use_global_router: 是否全局路由器。
        force_remove: True 则直接 remove_version；否则先 check_auto_rollback。
    """
    cid = str(candidate_id or "").strip()
    skill = str(skill_name or "").strip()
    if not cid or not skill:
        return {
            "ok": False,
            "error": "candidate_id_and_skill_required",
            "rollback_ok": False,
            **_honesty(),
        }
    rtr, prod_write, src = _resolve_router(router=router, use_global_router=use_global_router)
    reason = None
    if force_remove:
        rtr.remove_version(skill)
        reason = "manual_remove_version"
    else:
        reason = rtr.check_auto_rollback(skill) or "no_auto_rollback_trigger"
        if reason == "no_auto_rollback_trigger":
            rtr.remove_version(skill)
            reason = "forced_after_no_auto_trigger"

    step = advance_candidate_status(
        candidate_id=cid,
        from_status=from_status,
        to_status="rolled_back",
        actor=str(actor or "evo-canary"),
        evidence_ref=f"{evidence_ref}:rollback",
    )
    return {
        "ok": bool(step.get("ok")),
        "candidate_id": cid,
        "skill_name": skill,
        "rollback_ok": bool(step.get("ok")),
        "rollback_reason": reason,
        "status": str(step.get("status") or ("rolled_back" if step.get("ok") else from_status)),
        "status_step": step,
        "router_source": src,
        "error": "" if step.get("ok") else (step.get("error") or "status_transition_failed"),
        "note": "canary rollback + candidate status rolled_back",
        **_honesty(production_write=prod_write),
    }


def run_evo_canary_cutover_rollback_cycle(
    *,
    candidate_id: str,
    skill_name: str,
    version: str = "evo-cand",
    rollout_percentage: int = 5,
    actor: str = "evo-canary",
    evidence_ref: str = "d3-canary",
    router: Optional[Any] = None,
    use_global_router: bool = False,
) -> Dict[str, Any]:
    """一次完整切流→观察→回滚循环（默认沙箱路由器）。

    Args:
        candidate_id: 候选。
        skill_name: Skill。
        version: 版本标签。
        rollout_percentage: 灰度%。
        actor: 操作者。
        evidence_ref: 证据。
        router: 可选注入（同实例贯穿）。
        use_global_router: 全局路由器（慎用）。
    """
    rtr, prod_write, src = _resolve_router(router=router, use_global_router=use_global_router)
    cut = request_evo_canary_cutover(
        candidate_id=candidate_id,
        skill_name=skill_name,
        version=version,
        rollout_percentage=rollout_percentage,
        actor=actor,
        evidence_ref=evidence_ref,
        router=rtr,
        use_global_router=False,
    )
    obs = observe_evo_canary(skill_name=skill_name, router=rtr, use_global_router=False)
    rb = rollback_evo_canary(
        candidate_id=candidate_id,
        skill_name=skill_name,
        actor=actor,
        evidence_ref=evidence_ref,
        router=rtr,
        use_global_router=False,
    )
    ok = bool(cut.get("ok") and rb.get("ok"))
    return {
        "ok": ok,
        "cutover": cut,
        "observe": obs,
        "rollback": rb,
        "router_source": src,
        "cycle_complete": ok and rb.get("rollback_ok") is True,
        "note": "sandbox canary cutover↔rollback cycle; ≠ production traffic claim"
        if not prod_write
        else "global router cycle; production_write=true",
        **_honesty(production_write=prod_write),
    }


# L1 执行试点：探针后可选沙箱 Canary（硬禁默触全局路由）
_L1_EXEC_GENOME_IDS = frozenset(
    {
        "pipeline.stage_combo.v1",
        "routing.weights.v1",
        "timeout.retry.v1",
    }
)


def probe_optional_sandbox_canary_after_receipts(
    *,
    tenant_id: str = "",
) -> Dict[str, Any]:
    """L1：读生命体回执探针 → 给出可选沙箱 Canary 要约（不切流、不触全局路由）。

    Args:
        tenant_id: 租户。

    Returns:
        eligible 时含 canary_offer；use_global_router 恒 false。
    """
    from core.apps.digital_human.service.factory_agent_genome import (
        probe_lifeform_gene_receipts,
    )
    from core.harness.knowledge.domain_router import DomainRouter

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    probe = probe_lifeform_gene_receipts(tenant_id=tid)
    exec_hits: List[Dict[str, Any]] = []
    for item in probe.get("items") or []:
        if not isinstance(item, dict):
            continue
        gid = str(item.get("genome_id") or "")
        if gid not in _L1_EXEC_GENOME_IDS:
            continue
        if item.get("has_receipt") or item.get("registered"):
            exec_hits.append(
                {
                    "genome_id": gid,
                    "domain_id": item.get("domain_id"),
                    "registered": bool(item.get("registered")),
                    "has_receipt": bool(item.get("has_receipt")),
                }
            )
    eligible = any(h.get("has_receipt") for h in exec_hits) or any(
        h.get("registered") and h.get("genome_id") == "pipeline.stage_combo.v1"
        for h in exec_hits
    )
    offer = {
        "eligible": bool(eligible),
        "mode": "sandbox_local",
        "use_global_router": False,
        "production_write": False,
        "skill_name_default": "evo.exec.sandbox_probe",
        "rollout_percentage_default": 5,
        "note": (
            "可选沙箱 Canary；须显式 run_optional_sandbox_canary_after_probe；"
            "禁止默触全局 SkillRouter"
        ),
    }
    return {
        "ok": True,
        "tenant_id": tid,
        "probe_receipt_count": int(probe.get("receipt_count") or 0),
        "exec_genome_hits": exec_hits,
        "canary_offer": offer,
        "cutover": False,
        "applied": False,
        "e5_claimed": False,
        **_honesty(production_write=False),
        "note": "L1 probe→optional sandbox canary offer only",
    }


def run_optional_sandbox_canary_after_probe(
    *,
    tenant_id: str = "",
    candidate_id: str = "",
    skill_name: str = "evo.exec.sandbox_probe",
    rollout_percentage: int = 5,
    actor: str = "sandbox_probe_actor",
    use_global_router: bool = False,
) -> Dict[str, Any]:
    """在 L1 探针合格后跑一次沙箱 Canary 切流↔回滚；硬禁全局路由。

    Args:
        tenant_id: 租户。
        candidate_id: 候选 id；空则自动生成。
        skill_name: 沙箱 Skill 名。
        rollout_percentage: 灰度%。
        actor: 操作者。
        use_global_router: 若传入 True 一律拒绝（L1 安全锁）。
    """
    if use_global_router:
        return {
            "ok": False,
            "error": "l1_global_router_forbidden",
            "cutover": False,
            "use_global_router": False,
            "production_write": False,
            "e5_claimed": False,
            **_honesty(production_write=False),
            "note": "L1 optional canary refuses use_global_router=True",
        }
    offer = probe_optional_sandbox_canary_after_receipts(tenant_id=tenant_id)
    if not (offer.get("canary_offer") or {}).get("eligible"):
        return {
            "ok": False,
            "error": "l1_canary_not_eligible",
            "offer": offer,
            "cutover": False,
            "use_global_router": False,
            **_honesty(production_write=False),
            "note": "need exec genome receipt/register before sandbox canary",
        }
    import time

    cid = (candidate_id or "").strip() or f"l1-sandbox-{int(time.time())}"
    skill = (skill_name or "").strip() or "evo.exec.sandbox_probe"
    cycle = run_evo_canary_cutover_rollback_cycle(
        candidate_id=cid,
        skill_name=skill,
        version="l1-sandbox",
        rollout_percentage=int(rollout_percentage or 5),
        actor=actor,
        evidence_ref="l1-optional-sandbox-canary",
        use_global_router=False,
    )
    return {
        "ok": bool(cycle.get("ok")),
        "candidate_id": cid,
        "skill_name": skill,
        "offer": offer,
        "cycle": cycle,
        "use_global_router": False,
        "cutover": bool((cycle.get("cutover") or {}).get("ok")),
        "e5_claimed": False,
        **_honesty(production_write=False),
        "note": "L1 optional sandbox canary cycle; global router never touched",
    }
