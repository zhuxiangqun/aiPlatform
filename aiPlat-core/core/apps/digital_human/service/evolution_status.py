"""进化运营状态聚合快照（管理端：健康切片 + 人批 + 实验代理）。

非目标：不宣称 E5；不替代各域原生审计库；不把七目标宣称为系统域全集。
对齐进化系统 v1.0 §1.1（EvolutionStatus → 人批+实验运营面）。
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger("aiplat.digital_human.evolution_status")

_DEFAULT_APPROVAL_TTL_SEC = 30 * 86400


def _honesty_locks(
    *,
    production_write: bool = False,
    feeds_production_routing: bool = False,
    claim_eligible: bool = False,
) -> Dict[str, bool]:
    """附录 O 五字段回执（缺省 false）。"""
    return {
        "e5_claimed": False,
        "certified": False,
        "production_write": bool(production_write),
        "feeds_production_routing": bool(feeds_production_routing),
        "claim_eligible": bool(claim_eligible),
    }


def _decision_reason(row: Dict[str, Any]) -> str:
    decision = row.get("decision") if isinstance(row.get("decision"), dict) else {}
    return str(decision.get("reason") or "")[:300]


def _slim_proposal(row: Dict[str, Any], *, now: int) -> Dict[str, Any]:
    """提案台账 → 管理端人批卡片字段。"""
    pl = row.get("payload") if isinstance(row.get("payload"), dict) else {}
    created = int(row.get("created_at") or 0)
    updated = int(row.get("updated_at") or 0)
    status = str(row.get("status") or "")
    age_anchor = created or updated
    age_seconds = max(0, now - age_anchor) if age_anchor else 0
    approved_at = int(row.get("approved_at") or 0)
    expires = int(row.get("approval_expires_at") or 0)
    if not approved_at:
        decision = row.get("decision") if isinstance(row.get("decision"), dict) else {}
        if str(decision.get("decision") or "") == "approve":
            approved_at = int(decision.get("at") or updated or 0)
    return {
        "id": row.get("id"),
        "kind": row.get("kind"),
        "title": row.get("title"),
        "summary": row.get("summary"),
        "status": status,
        "created_at": created or None,
        "updated_at": updated or None,
        "goal_id": pl.get("goal_id") or row.get("goal_id"),
        "domain_id": pl.get("domain_id") or row.get("domain_id") or "",
        "genome_id": pl.get("genome_id") or row.get("genome_id") or "",
        "experiment_id": pl.get("experiment_id") or "",
        "budget_ref": pl.get("budget_ref") or "",
        "evidence_ref": pl.get("evidence_ref") or row.get("evidence_ref") or "",
        "expected_benefit": pl.get("expected_benefit") or "",
        "suggested_action": pl.get("suggested_action") or pl.get("guidance") or "",
        "decision": row.get("decision"),
        "rejection_reason": _decision_reason(row)
        if status in ("REJECTED", "HUMAN_REJECTED", "SAFETY_REJECTED")
        else "",
        "age_seconds": age_seconds,
        "age_hours": round(age_seconds / 3600.0, 2) if age_seconds else 0.0,
        "approved_at": approved_at or None,
        "approval_expires_at": expires or None,
        "approval_expired": bool(expires and now > expires),
        "honesty_locks": _honesty_locks(
            production_write=bool(row.get("production_write") or pl.get("production_write")),
            feeds_production_routing=bool(
                row.get("feeds_production_routing") or pl.get("feeds_production_routing")
            ),
        ),
        "production_model_changed": False,
    }


def _experiments_from_proposals(slim: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """从提案派生实验运营代理行（完整 Experiment 运行时未产品化前的可见面）。"""
    out: List[Dict[str, Any]] = []
    for p in slim:
        kind = str(p.get("kind") or "")
        genome_id = str(p.get("genome_id") or "")
        experiment_id = str(p.get("experiment_id") or "")
        if not (experiment_id or genome_id or kind == "pilot_config"):
            continue
        eid = experiment_id or f"proxy:{p.get('id')}"
        out.append(
            {
                "experiment_id": eid,
                "proxy": True,
                "proposal_id": p.get("id"),
                "domain_id": p.get("domain_id") or ("D.exec" if kind == "pilot_config" else ""),
                "genome_id": genome_id or (str(p.get("title") or "")[:64]),
                "hypothesis": str(p.get("summary") or p.get("title") or "")[:240],
                "budget_ref": p.get("budget_ref") or "",
                "status": p.get("status"),
                "kind": kind,
                "production_write_intent": False,
                "e5_claimed": False,
                "honesty_locks": p.get("honesty_locks") or _honesty_locks(),
                "note": "proxy_from_proposal; full Experiment store not productized",
            }
        )
    return out


def _timeline_from_proposals(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """从提案台账推导时间线事件。"""
    events: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        pid = str(row.get("id") or "")
        kind = str(row.get("kind") or "")
        title = str(row.get("title") or "")[:80]
        created = int(row.get("created_at") or 0)
        if created:
            events.append(
                {
                    "ts": created,
                    "event": "created",
                    "proposal_id": pid,
                    "kind": kind,
                    "title": title,
                    "status": "HUMAN_GATE",
                    "summary": str(row.get("summary") or "")[:160],
                }
            )
        decision = row.get("decision") if isinstance(row.get("decision"), dict) else None
        if decision:
            at = int(decision.get("at") or row.get("updated_at") or 0)
            dec = str(decision.get("decision") or "")
            events.append(
                {
                    "ts": at,
                    "event": dec or "decided",
                    "proposal_id": pid,
                    "kind": kind,
                    "title": title,
                    "status": str(row.get("status") or ""),
                    "actor": str(decision.get("actor") or ""),
                    "reason": str(decision.get("reason") or "")[:200],
                }
            )
        st = str(row.get("status") or "")
        if st == "APPLIED" and row.get("apply_result"):
            events.append(
                {
                    "ts": int(row.get("updated_at") or created or 0),
                    "event": "applied",
                    "proposal_id": pid,
                    "kind": kind,
                    "title": title,
                    "status": st,
                    "summary": str((row.get("apply_result") or {}).get("note") or "")[:160],
                }
            )
        if st == "ROLLED_BACK":
            events.append(
                {
                    "ts": int(row.get("updated_at") or 0),
                    "event": "rolled_back",
                    "proposal_id": pid,
                    "kind": kind,
                    "title": title,
                    "status": st,
                    "reason": str((decision or {}).get("reason") or "")[:200],
                }
            )
    events.sort(key=lambda e: int(e.get("ts") or 0), reverse=True)
    return events


def get_evolution_status_snapshot(*, limit: int = 50) -> Dict[str, Any]:
    """聚合健康切片 + 人批运营字段 + 实验代理列表。

    Args:
        limit: 提案/时间线条数上限。

    Returns:
        goals / series / proposals / pending / experiments / honesty_locks；e5_claimed 恒 false。
    """
    from core.apps.digital_human.service.evolution_goals import measure_all_evolution_goals
    from core.apps.digital_human.service.evolution_experiments import list_evolution_experiments
    from core.apps.digital_human.service.evolution_proposals import (
        STATUS_APPLIED,
        STATUS_HUMAN_GATE,
        STATUS_HUMAN_REJECTED,
        STATUS_REJECTED,
        list_evolution_proposals,
        pending_human_gate_count,
    )

    lim = max(1, min(200, int(limit)))
    now = int(time.time())
    try:
        goals = measure_all_evolution_goals()
    except Exception as e:
        logger.debug("measure goals failed", exc_info=True)
        goals = {"ok": False, "reason": str(e), "goals": [], "e5_claimed": False}

    series: Dict[str, List[Dict[str, Any]]] = {}
    try:
        from core.apps.digital_human.service.evolution_metrics import (
            append_goal_metrics,
            load_all_series,
        )

        goal_rows = goals.get("goals") if isinstance(goals, dict) else None
        if isinstance(goal_rows, list) and goal_rows:
            append_goal_metrics(
                [
                    {
                        "goal_id": g.get("goal_id"),
                        "value": g.get("value"),
                        "meets": g.get("meets"),
                        "baseline_missing": g.get("baseline_missing"),
                        "ts": g.get("measured_at"),
                    }
                    for g in goal_rows
                    if isinstance(g, dict) and g.get("goal_id")
                ]
            )
        series = load_all_series(limit_per_goal=200)
    except Exception:
        logger.debug("goal metrics append/load failed", exc_info=True)
        series = {}

    proposals = list_evolution_proposals(limit=lim)
    slim = [_slim_proposal(row, now=now) for row in proposals if isinstance(row, dict)]
    pending = [p for p in slim if str(p.get("status") or "") == STATUS_HUMAN_GATE]
    applied = [p for p in slim if str(p.get("status") or "") == STATUS_APPLIED]
    rejected = [
        p
        for p in slim
        if str(p.get("status") or "") in (STATUS_REJECTED, STATUS_HUMAN_REJECTED, "SAFETY_REJECTED")
    ]
    timeline = _timeline_from_proposals(proposals)[:lim]
    proxy_exps = _experiments_from_proposals(slim)
    stored: List[Dict[str, Any]] = []
    try:
        for row in list_evolution_experiments(limit=lim):
            if not isinstance(row, dict):
                continue
            stored.append(
                {
                    "experiment_id": row.get("experiment_id"),
                    "proxy": False,
                    "proposal_id": row.get("proposal_id") or "",
                    "domain_id": row.get("domain_id") or "",
                    "genome_id": row.get("genome_id") or "",
                    "hypothesis": row.get("hypothesis") or "",
                    "budget_ref": row.get("budget_ref") or "",
                    "evaluation_profile": row.get("evaluation_profile") or "",
                    "status": row.get("status") or "draft",
                    "kind": "experiment",
                    "owner": row.get("owner") or "",
                    "risk_class": row.get("risk_class") or "",
                    "production_write_intent": bool(row.get("production_write_intent")),
                    "e5_claimed": False,
                    "honesty_locks": row.get("honesty_locks")
                    or {
                        "e5_claimed": False,
                        "certified": False,
                        "production_write": False,
                        "feeds_production_routing": False,
                        "claim_eligible": False,
                    },
                    "note": "persisted_experiment",
                }
            )
    except Exception:
        logger.debug("list experiments failed", exc_info=True)
    # 真实实验在前，提案代理在后（同 experiment_id 去重）
    seen = {str(x.get("experiment_id") or "") for x in stored}
    experiments = stored + [
        p for p in proxy_exps if str(p.get("experiment_id") or "") not in seen
    ]

    oldest_pending_hours: Optional[float] = None
    if pending:
        oldest_pending_hours = max(float(p.get("age_hours") or 0) for p in pending)

    honesty = _honesty_locks()
    freeze: Dict[str, Any] = {"active": False, "ok": True}
    try:
        from core.apps.digital_human.service.evolution_freeze import get_evolution_freeze_state

        freeze = get_evolution_freeze_state(now=now)
    except Exception:
        logger.debug("freeze state failed", exc_info=True)
    raci: Dict[str, Any] = {"ok": False, "core_ready_eligible": False}
    freeze_policy: Dict[str, Any] = {
        "policy": "security_or_owner",
        "actors": [],
        "note": "OD4: Owner ∪ security_veto",
    }
    try:
        from core.apps.digital_human.service.evolution_raci import (
            list_freeze_authorized_actors,
            load_raci_roster,
        )

        raci = load_raci_roster()
        freeze_policy = list_freeze_authorized_actors()
    except Exception:
        logger.debug("raci/freeze_policy load failed", exc_info=True)
    import os

    search_policy = {
        "harness_allow_unmanaged_default": True,
        "facade_allow_unmanaged_default": False,
        "require_experiment_env": "AIPLAT_EVO_REQUIRE_EXPERIMENT",
        "require_experiment_active": str(
            os.environ.get("AIPLAT_EVO_REQUIRE_EXPERIMENT") or ""
        ).strip().lower()
        in ("1", "true", "yes", "on"),
        "note": (
            "Facade/HTTP Neg-UM by default; harness/suite opt-in; "
            "env AIPLAT_EVO_REQUIRE_EXPERIMENT forces harness too"
        ),
    }
    drills: Dict[str, Any] = {"ok": True, "count": 0}
    try:
        from core.apps.digital_human.service.evolution_drills import evolution_drill_ops_summary

        drills = evolution_drill_ops_summary(limit=10)
    except Exception:
        logger.debug("drill ops summary failed", exc_info=True)
    production_auth: Dict[str, Any] = {"count": 0, "active_count": 0}
    try:
        from core.apps.digital_human.service.evolution_production_auth import (
            list_production_write_auths,
        )

        auths = list_production_write_auths(limit=20)
        active = [a for a in auths if str(a.get("status") or "") == "active"]
        production_auth = {
            "count": len(auths),
            "active_count": len(active),
            "latest_auth_id": (auths[0].get("auth_id") if auths else ""),
        }
    except Exception:
        logger.debug("production auth list failed", exc_info=True)
    negatives: Dict[str, Any] = {"ok": False}
    try:
        from core.apps.evaluation.evo_compute_negatives_suite import run_evo_system_negatives_suite

        # 运营面只读摘要：跑轻量负向套件（无生产写）
        negatives = run_evo_system_negatives_suite()
    except Exception as e:
        logger.debug("negatives suite failed", exc_info=True)
        negatives = {"ok": False, "reason": str(e)[:120], "core_ready": False}
    lineage: Dict[str, Any] = {"ok": True, "count": 0}
    try:
        from core.harness.evo_compute.lineage_store import lineage_ops_summary

        lineage = lineage_ops_summary(limit=20)
    except Exception:
        logger.debug("lineage ops summary failed", exc_info=True)
    ais_journal: Dict[str, Any] = {"ok": True, "count": 0}
    try:
        from core.harness.evo_compute.ais_journal import ais_ops_summary

        ais_journal = ais_ops_summary(limit=20)
    except Exception:
        logger.debug("ais journal summary failed", exc_info=True)
    ports: Dict[str, Any] = {"ok": True, "ev14_certified": False}
    try:
        from core.harness.evo_compute.ports import ports_contract_summary

        ports = ports_contract_summary()
    except Exception:
        logger.debug("ports contract summary failed", exc_info=True)
    core_approval: Dict[str, Any] = {
        "ok": False,
        "core_ready": False,
        "authority": "core_approval_record",
    }
    try:
        from core.harness.evo_compute.core_approval import get_evo_core_approval_status

        core_approval = get_evo_core_approval_status()
    except Exception as e:
        logger.debug("core approval status failed", exc_info=True)
        core_approval = {
            "ok": False,
            "core_ready": False,
            "reason": str(e)[:120],
            "authority": "core_approval_record",
        }
    return {
        "ok": True,
        "generated_at": now,
        "goals": goals,
        "series": series,
        "proposals": slim,
        "pending": pending,
        "applied": applied,
        "rejected": rejected,
        "pending_count": pending_human_gate_count(),
        "oldest_pending_age_hours": oldest_pending_hours,
        "experiments": experiments,
        "experiment_runtime": "jsonl+proxy",  # EV16 最小持久化 + 提案代理
        "experiment_stored_count": len(stored),
        "experiment_proxy_count": max(0, len(experiments) - len(stored)),
        "timeline": timeline,
        "freeze": freeze,
        "freeze_policy": {
            "policy": freeze_policy.get("policy") or "security_or_owner",
            "actors": freeze_policy.get("actors") or [],
            "ok": bool(freeze_policy.get("ok")),
            "note": freeze_policy.get("note")
            or "OD4: Security veto ∪ Owner may toggle freeze; ≠ core_ready",
        },
        "raci": {
            "ok": bool(raci.get("ok")),
            "core_ready_eligible": bool(raci.get("core_ready_eligible")),
            "approver_gaps": raci.get("approver_gaps") or [],
            "signoff": raci.get("signoff") or {},
            "entry_count": len(raci.get("entries") or []),
            "path": raci.get("path") or "",
        },
        "search_policy": search_policy,
        "drills": drills,
        "production_auth": production_auth,
        "negatives": {
            "ok": bool(negatives.get("ok")),
            "n21_core_negatives_ok": bool(negatives.get("n21_core_negatives_ok")),
            "n22_extended_negatives_ok": bool(negatives.get("n22_extended_negatives_ok")),
            "passed": negatives.get("passed"),
            "total": negatives.get("total"),
            "core_ready": False,
            "certified": False,
            "note": "suite receipt core_ready stays false; see core_approval",
        },
        "core_approval": {
            "ok": bool(core_approval.get("ok")),
            "core_ready": bool(core_approval.get("core_ready")),
            "decision": core_approval.get("decision") or "",
            "decision_effective": core_approval.get("decision_effective") or "",
            "record_id": core_approval.get("record_id") or "",
            "authority": core_approval.get("authority") or "core_approval_record",
            "path": core_approval.get("path") or "",
            "approval_date": core_approval.get("approval_date") or "",
            "certified": False,
            "e5_claimed": False,
        },
        "lineage": {
            "ok": bool(lineage.get("ok")),
            "count": lineage.get("count"),
            "latest_candidate_id": (lineage.get("latest") or {}).get("candidate_id")
            if isinstance(lineage.get("latest"), dict)
            else "",
            "note": lineage.get("note") or "",
        },
        "ais_journal": {
            "ok": bool(ais_journal.get("ok")),
            "count": ais_journal.get("count"),
            "latest_n_hits": (ais_journal.get("latest") or {}).get("n_hits")
            if isinstance(ais_journal.get("latest"), dict)
            else None,
            "note": ais_journal.get("note") or "",
            "auto_remediate": False,
        },
        "ports": {
            "ok": bool(ports.get("ok")),
            "ports": ports.get("ports") or {},
            "reference_impl": ports.get("reference_impl") or {},
            "ev14_certified": False,
            "note": ports.get("note") or "",
        },
        "honesty_locks": honesty,
        "e5_claimed": False,
        "certified": False,
        "production_write": False,
        "feeds_production_routing": False,
        "claim_eligible": False,
        "production_model_changed": False,
        "ui": {
            "title": "进化运营",
            "health_label": "健康切片（≠ 系统进化域全集）",
            "gate_label": "人批工作台",
            "experiment_label": "实验运营",
            "freeze_label": "冻结窗",
            "drill_label": "回滚演练",
        },
        "note": (
            "ops console: health + HUMAN_GATE + experiments + freeze + EV19 drills; "
            "reject needs reason; not E5; not production model routing; "
            "documentary core_ready via core_approval (suite field stays false)"
        ),
        "default_approval_ttl_sec": _DEFAULT_APPROVAL_TTL_SEC,
    }
