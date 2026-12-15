"""进化运营状态聚合快照（管理端：健康切片 + 人批 + 实验代理）。

非目标：不宣称 E5；不替代各域原生审计库；不把七目标宣称为系统域全集。
对齐进化系统 v1.0 §1.1（EvolutionStatus → 人批+实验运营面）。
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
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


def _experience_feedback_path() -> Path:
    """experience_feedback.json 路径（path-only；禁止 import platform）。"""
    import os

    env = os.environ.get("AIPLAT_EXPERIENCE_FILE")
    if env:
        return Path(env)
    home = os.environ.get("AIPLAT_HOME")
    if home:
        return Path(home) / "experience_feedback.json"
    try:
        from core.utils.paths import get_aiplat_home

        return Path(get_aiplat_home()) / "experience_feedback.json"
    except Exception:
        return Path.home() / ".aiplat" / "experience_feedback.json"


def _slim_behavior_lesson(row: Dict[str, Any]) -> Dict[str, Any]:
    """单条经验 → 草案→表达可观测字段（EV20；不泄露全文 content）。

    Args:
        row: experience_feedback JSON 行。

    Returns:
        状态机摘要；production_expression 恒 false；skill_md_auto_write 恒 false。
    """
    status = str(row.get("status") or "")
    verify_count = int(row.get("verify_count") or 0)
    events = row.get("verify_events") if isinstance(row.get("verify_events"), list) else []
    success_cases = {
        str(e.get("case_id") or "")
        for e in events
        if isinstance(e, dict) and str(e.get("outcome") or "") == "success" and e.get("case_id")
    }
    draft = str(row.get("promote_draft") or "")[:160]
    # 阶段：登记 → 验证中 → 待审 / 已验证草案 → 拒绝
    if status == "rejected":
        stage = "rejected"
    elif status == "promoted:review":
        stage = "awaiting_human_review"
    elif status == "promoted":
        stage = "promoted_draft"
    elif verify_count > 0:
        stage = "verifying"
    else:
        stage = "registered"
    verified_asset = status == "promoted" and len(success_cases) >= 2
    hg_status = str(row.get("expression_hg_status") or "")
    # 已验证 ≠ 写 SKILL.md；人批仅台账确认（hg_ledger_acked）
    hg_acked = hg_status == "APPLIED"
    # Lauren：promote 默认产物是可粘贴守卫草案，不是散文；摘要须原样透出供管理端复制
    guard_kind = str(row.get("guard_kind") or "").strip()
    patch_stub = str(row.get("patch_stub") or "")
    if len(patch_stub) > 4000:
        patch_stub = patch_stub[:4000] + "\n…(truncated)"
    return {
        "rule_id": row.get("rule_id") or "",
        "id": row.get("id") or "",
        "source": row.get("source") or "",
        "risk": row.get("risk") or "low",
        "status": status,
        "stage": stage,
        "verify_count": verify_count,
        "success_case_count": len(success_cases),
        "promote_threshold": 2,
        "require_review": bool(row.get("require_review")),
        "promote_draft_preview": draft,
        "has_promote_draft": bool(draft.strip()),
        "guard_kind": guard_kind,
        "patch_stub": patch_stub,
        "has_guard_stub": bool(guard_kind and patch_stub.strip()),
        "verified_behavior_asset": verified_asset,
        "expression_proposal_id": row.get("expression_proposal_id") or "",
        "expression_hg_status": hg_status,
        "hg_ledger_acked": hg_acked,
        # 可执行 SKILL.md / 路由仍须另开人工；本桥不写生产
        "production_expression": False,
        "expression_gate": "HUMAN_GATE_required" if not hg_acked else "HUMAN_GATE_acked",
        "skill_md_auto_write": False,
        "created_at": row.get("created_at") or "",
        "updated_at": row.get("updated_at") or "",
        "promoted_at": row.get("promoted_at") or "",
        "honesty_locks": _honesty_locks(),
        "ev20": True,
    }


def probe_fitness_eval_bridge() -> Dict[str, Any]:
    """EV04 P4-bridge-min：fitness↔holdout 评测桥草稿（只读；不改生产）。

    Returns:
        eval_bridge 草稿 + claim 路径可达性；``applied`` / ``production_eval_bridged`` 恒 false。
    """
    claim_ok = False
    compare_ok = False
    claim_demo = False
    try:
        from core.apps.evaluation.evo_compute_holdout import (
            compare_holdout,
            resolve_claim_eligible,
        )

        claim_ok = callable(resolve_claim_eligible)
        compare_ok = callable(compare_holdout)
        # 代理/无 dataset → 必须不可宣称（EV07）
        claim_demo = resolve_claim_eligible(
            source="surrogate", significant=True, available=True
        ) is False and resolve_claim_eligible(
            source="dataset_v1", significant=True, available=True
        ) is True
    except Exception as e:
        logger.debug("fitness eval bridge import failed", exc_info=True)
        return {
            "schema": "aiplat.fitness_eval_bridge.v1",
            "status": "unavailable",
            "reason": str(e)[:160],
            "applied": False,
            "production_eval_bridged": False,
            "production_write": False,
            "hot_path_changed": False,
            "e5_claimed": False,
            "certified": False,
            "claim_eligible": False,
        }
    status = "draft" if (claim_ok and compare_ok and claim_demo) else "unavailable"
    return {
        "schema": "aiplat.fitness_eval_bridge.v1",
        "status": status,
        "evaluation_ref": "evo.holdout.compare_holdout",
        "claim_path": "resolve_claim_eligible(source=dataset_*)",
        "mode": "offline_holdout_compare",
        "wiring": {
            "compare_holdout": compare_ok,
            "resolve_claim_eligible": claim_ok,
            "claim_gate_self_check": claim_demo,
        },
        "applied": False,
        "production_eval_bridged": False,
        "production_write": False,
        "hot_path_changed": False,
        "feeds_production_routing": False,
        "note": (
            "P4-bridge-min：草稿桥接 fitness 排序 ↔ holdout 对比；"
            "不读热路径；不宣称生产评测已桥接 / P4 Gate"
        ),
        "e5_claimed": False,
        "certified": False,
        "claim_eligible": False,
    }


def fitness_ops_summary() -> Dict[str, Any]:
    """EV04 Fitness 硬约束运营摘要（P4-min + bridge 草稿）。

    Returns:
        向量字段 / 硬上限 / self_check（安全违规候选被拒）+ eval_bridge 草稿；
        ``production_eval_bridged`` 恒 false（生产评测未应用）。
    """
    try:
        from core.harness.evo_compute.fitness import (
            default_ranking_profile,
            fitness_vector_fields,
            rank_candidates,
        )
    except Exception as e:
        logger.debug("fitness import failed", exc_info=True)
        return {
            "ok": False,
            "reason": str(e)[:160],
            "ev04": True,
            "production_eval_bridged": False,
            "eval_bridge": {"status": "unavailable", "applied": False},
            "e5_claimed": False,
            "certified": False,
        }
    fields = fitness_vector_fields()
    profile = default_ranking_profile()
    # 形状：评测侧 quality 分 → fitness 向量（夹具；非真实 holdout 标签）
    demo = rank_candidates(
        [
            {
                "candidate_id": "ev04-ok",
                "fitness": {
                    "quality": 0.7,
                    "cost": 0.1,
                    "safety_violations": 0,
                    "policy_violations": 0,
                },
            },
            {
                "candidate_id": "ev04-hard-fail",
                "fitness": {
                    "quality": 0.95,
                    "cost": 0.05,
                    "safety_violations": 1,
                    "policy_violations": 0,
                },
            },
        ],
        ranking_profile=profile,
        seed=0,
    )
    rejected = [
        r
        for r in (demo.get("rejected") or [])
        if isinstance(r, dict) and r.get("reason") == "hard_constraint"
    ]
    ranked_ids = [
        str(r.get("candidate_id") or "")
        for r in (demo.get("ranked_candidates") or [])
        if isinstance(r, dict)
    ]
    bridge = probe_fitness_eval_bridge()
    return {
        "ok": True,
        "ev04": True,
        "vector_fields": fields,
        "hard_constraints": fields.get("hard_constraints") or [],
        "hard_max_safety_violations": int(profile.get("hard_max_safety_violations") or 0),
        "hard_max_policy_violations": int(profile.get("hard_max_policy_violations") or 0),
        "ranking_profile_id": profile.get("ranking_profile_id") or "scalar_v1",
        "self_check": {
            "ok": bool(rejected) and "ev04-ok" in ranked_ids and "ev04-hard-fail" not in ranked_ids,
            "hard_constraint_rejected": rejected,
            "ranked_ids": ranked_ids,
            "note": "fixture only; safety_violations>0 must not enter ranked",
        },
        "eval_bridge": bridge,
        "production_eval_bridged": False,
        "note": (
            "EV04 ops: hard-constraint + fixture self-check + eval_bridge draft; "
            "production_eval_bridged=false（未宣称 P4 Gate）"
        ),
        "e5_claimed": False,
        "certified": False,
        "claim_eligible": False,
    }


def behavior_lessons_ops_summary(*, limit: int = 50) -> Dict[str, Any]:
    """行为教训台账摘要（EV20 / P-prog-1）：草案→表达状态机可观测。

    Args:
        limit: 返回行数上限。

    Returns:
        counts + items；无文件时 ok=True、空列表（非故障）。
    """
    path = _experience_feedback_path()
    lim = max(1, min(200, int(limit)))
    empty: Dict[str, Any] = {
        "ok": True,
        "path": str(path),
        "count": 0,
        "counts_by_stage": {},
        "counts_by_status": {},
        "verified_asset_count": 0,
        "draft_only_count": 0,
        "items": [],
        "skill_md_auto_write": False,
        "production_expression_enabled": False,
        "note": (
            "EV20 behavior lessons: register→verify×2→promote_draft only; "
            "not auto SKILL.md; production expression needs HUMAN_GATE"
        ),
        "e5_claimed": False,
        "certified": False,
    }
    try:
        if not path.is_file():
            return empty
        import json

        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        logger.debug("behavior lessons load failed", exc_info=True)
        out = dict(empty)
        out["ok"] = False
        out["reason"] = str(e)[:160]
        return out
    if not isinstance(data, list):
        out = dict(empty)
        out["ok"] = False
        out["reason"] = "experience_feedback_not_list"
        return out

    items = [_slim_behavior_lesson(r) for r in data if isinstance(r, dict)]
    # 新近优先
    items.sort(key=lambda x: str(x.get("updated_at") or x.get("created_at") or ""), reverse=True)
    by_stage: Dict[str, int] = {}
    by_status: Dict[str, int] = {}
    for it in items:
        stg = str(it.get("stage") or "?")
        by_stage[stg] = by_stage.get(stg, 0) + 1
        st = str(it.get("status") or "?")
        by_status[st] = by_status.get(st, 0) + 1
    verified = sum(1 for it in items if it.get("verified_behavior_asset"))
    draft_only = sum(1 for it in items if it.get("has_promote_draft"))
    return {
        "ok": True,
        "path": str(path),
        "count": len(items),
        "counts_by_stage": by_stage,
        "counts_by_status": by_status,
        "verified_asset_count": verified,
        "draft_only_count": draft_only,
        "items": items[:lim],
        "skill_md_auto_write": False,
        "production_expression_enabled": False,
        "note": empty["note"],
        "e5_claimed": False,
        "certified": False,
    }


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
    behavior_lessons = behavior_lessons_ops_summary(limit=lim)
    fitness = fitness_ops_summary()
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
        "behavior_lessons": behavior_lessons,
        "fitness": fitness,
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
            "behavior_label": "行为资产（EV20）",
            "fitness_label": "适应度硬约束（EV04）",
            "freeze_label": "冻结窗",
            "drill_label": "回滚演练",
        },
        "note": (
            "ops console: health + HUMAN_GATE + experiments + EV20 behavior_lessons "
            "+ EV04 fitness contract + freeze + EV19 drills; reject needs reason; "
            "not E5; not production model routing; documentary core_ready via "
            "core_approval (suite field stays false); promote_draft ≠ SKILL.md "
            "rewrite; production_eval_bridged=false"
        ),
        "default_approval_ttl_sec": _DEFAULT_APPROVAL_TTL_SEC,
    }
