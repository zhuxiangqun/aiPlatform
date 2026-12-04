# core-routing: allowed (digital-human harness status/decide/rollback — core capability, not an app module)
"""进化运营状态与人批/回滚/实验/冻结 HTTP 入口。

GET  /api/core/digital-human/evolution/status
GET  /api/core/digital-human/evolution/core-approval
GET  /api/core/digital-human/evolution/experiments
POST /api/core/digital-human/evolution/experiments
GET  /api/core/digital-human/evolution/freeze
POST /api/core/digital-human/evolution/freeze
GET  /api/core/digital-human/evolution/raci
GET  /api/core/digital-human/evolution/drills
POST /api/core/digital-human/evolution/drills/run
GET  /api/core/digital-human/evolution/production-auth
POST /api/core/digital-human/evolution/production-auth
POST /api/core/digital-human/evolution/stub-host/journey
POST /api/core/digital-human/evolution/negatives/run
GET  /api/core/digital-human/evolution/behavior-lessons
POST /api/core/digital-human/evolution/behavior-validate
POST /api/core/digital-human/evolution/behavior-lessons/propose-expression
POST /api/core/digital-human/evolution/proposals/{id}/decide
POST /api/core/digital-human/evolution/proposals/{id}/rollback
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Query, Request

from core.api.deps import actor_from_http

router = APIRouter(tags=["digital-human-evolution"])


@router.get("/digital-human/evolution/status", response_model=Dict[str, Any])
async def evolution_status(limit: int = Query(50, ge=1, le=200)):
    """聚合健康切片、人批队列（账龄/拒绝原因）与实验代理列表。

    Args:
        limit: 提案/时间线条数上限。
    """
    from core.api.core_facade import get_digital_human_evolution_status

    return get_digital_human_evolution_status(limit=limit)


@router.get("/digital-human/evolution/behavior-lessons", response_model=Dict[str, Any])
async def evolution_behavior_lessons(limit: int = Query(50, ge=1, le=200)):
    """EV20 行为教训台账（登记→验证→promote_draft；不改 SKILL.md）。

    Args:
        limit: 条数上限。
    """
    from core.api.core_facade import get_digital_human_behavior_lessons

    return get_digital_human_behavior_lessons(limit=limit)


@router.post("/digital-human/evolution/behavior-validate", response_model=Dict[str, Any])
async def evolution_behavior_validate(
    body: Optional[Dict[str, Any]] = Body(default=None),
):
    """EV20 最小对照复跑（EvaluatePort 夹具 → record_verification 载荷）。

    Args:
        body: ``case`` 字典，或 ``path`` 指向样例/个案文件；二者至少其一。
    """
    from core.api.core_facade import run_digital_human_behavior_validate

    payload = body if isinstance(body, dict) else {}
    path = str(payload.get("path") or "").strip()
    case = payload.get("case") if isinstance(payload.get("case"), dict) else payload
    # 若顶层已是个案字段，直接当 case；显式 path 优先
    if path:
        return run_digital_human_behavior_validate(path=path)
    if not isinstance(case, dict) or not (
        case.get("behavior_lesson_id") or case.get("rule_id") or case.get("case_id")
    ):
        return {
            "ok": False,
            "reason": "case_or_path_required",
            "e5_claimed": False,
            "certified": False,
            "skill_md_auto_write": False,
        }
    return run_digital_human_behavior_validate(case=case)


@router.post(
    "/digital-human/evolution/behavior-lessons/propose-expression",
    response_model=Dict[str, Any],
)
async def evolution_behavior_propose_expression(
    http_request: Request,
    body: Optional[Dict[str, Any]] = Body(default=None),
):
    """EV20：已验证 promote_draft → HUMAN_GATE（不改 SKILL.md）。

    Args:
        http_request: HTTP 请求。
        body: ``rule_id`` 必填。
    """
    from core.api.core_facade import propose_digital_human_behavior_lesson_expression

    payload = body if isinstance(body, dict) else {}
    actor0 = actor_from_http(http_request, payload)
    actor = str(actor0.get("actor_id") or payload.get("actor") or "user")
    rule_id = str(payload.get("rule_id") or "").strip()
    if not rule_id:
        return {
            "ok": False,
            "reason": "rule_id_required",
            "skill_md_auto_write": False,
            "e5_claimed": False,
        }
    return propose_digital_human_behavior_lesson_expression(
        rule_id=rule_id,
        actor=actor,
        tenant_id=str(payload.get("tenant_id") or ""),
    )
@router.get("/digital-human/evolution/experiments", response_model=Dict[str, Any])
async def evolution_experiments_list(
    limit: int = Query(50, ge=1, le=200),
    status: str = Query("", max_length=64),
):
    """列出进化实验台账。

    Args:
        limit: 条数上限。
        status: 可选状态过滤。
    """
    from core.api.core_facade import list_digital_human_evolution_experiments

    rows = list_digital_human_evolution_experiments(limit=limit, status=status)
    return {"ok": True, "experiments": rows, "e5_claimed": False}


@router.post("/digital-human/evolution/experiments", response_model=Dict[str, Any])
async def evolution_experiments_create(
    http_request: Request,
    body: Optional[Dict[str, Any]] = Body(default=None),
):
    """创建进化实验（EV16 最小字段；禁止 e5_claimed=true）。

    Args:
        http_request: HTTP 请求。
        body: domain_id/genome_id/hypothesis/budget_ref/evaluation_profile 等。
    """
    from core.api.core_facade import create_digital_human_evolution_experiment

    payload = body if isinstance(body, dict) else {}
    actor0 = actor_from_http(http_request, payload)
    owner = str(payload.get("owner") or actor0.get("actor_id") or "platform-oncall")
    if payload.get("e5_claimed") is True:
        return {"ok": False, "reason": "evo.e5_claim_forbidden", "e5_claimed": False}
    return create_digital_human_evolution_experiment(
        domain_id=str(payload.get("domain_id") or ""),
        genome_id=str(payload.get("genome_id") or ""),
        hypothesis=str(payload.get("hypothesis") or ""),
        budget_ref=str(payload.get("budget_ref") or ""),
        evaluation_profile=str(payload.get("evaluation_profile") or ""),
        owner=owner,
        risk_class=str(payload.get("risk_class") or "medium"),
        production_write_intent=bool(payload.get("production_write_intent")),
        experiment_id=str(payload.get("experiment_id") or ""),
        proposal_id=str(payload.get("proposal_id") or ""),
    )


@router.get("/digital-human/evolution/freeze", response_model=Dict[str, Any])
async def evolution_freeze_get():
    """读取进化冻结窗状态（EV18）。"""
    from core.api.core_facade import get_digital_human_evolution_freeze

    return get_digital_human_evolution_freeze()


@router.post("/digital-human/evolution/freeze", response_model=Dict[str, Any])
async def evolution_freeze_set(
    http_request: Request,
    body: Optional[Dict[str, Any]] = Body(default=None),
):
    """开启或关闭进化冻结窗（期间禁止新 production_write，允许 rollback）。

    Args:
        http_request: HTTP 请求。
        body: active/reason/duration_sec/ends_at。
    """
    from core.api.core_facade import set_digital_human_evolution_freeze

    payload = body if isinstance(body, dict) else {}
    actor0 = actor_from_http(http_request, payload)
    actor = str(payload.get("actor") or actor0.get("actor_id") or "platform-oncall")
    active = payload.get("active")
    if isinstance(active, str):
        active = active.strip().lower() in ("1", "true", "yes", "on")
    return set_digital_human_evolution_freeze(
        active=bool(active),
        actor=actor,
        reason=str(payload.get("reason") or ""),
        duration_sec=int(payload.get("duration_sec") or 0),
        ends_at=int(payload.get("ends_at") or 0),
    )


@router.get("/digital-human/evolution/raci", response_model=Dict[str, Any])
async def evolution_raci_get():
    """RACI 名册摘要（角色草稿；signoff.filled=false 不得 core_ready）。"""
    from core.api.core_facade import get_digital_human_evolution_raci

    return get_digital_human_evolution_raci()


@router.get("/digital-human/evolution/drills", response_model=Dict[str, Any])
async def evolution_drills_list(limit: int = Query(50, ge=1, le=200)):
    """列出 EV19 回滚演练台账。

    Args:
        limit: 条数上限。
    """
    from core.api.core_facade import (
        get_digital_human_evolution_drill_summary,
        list_digital_human_evolution_drills,
    )

    rows = list_digital_human_evolution_drills(limit=limit)
    summary = get_digital_human_evolution_drill_summary(limit=limit)
    return {
        "ok": True,
        "drills": rows,
        "summary": summary,
        "e5_claimed": False,
        "production_write": False,
    }


@router.post("/digital-human/evolution/drills/run", response_model=Dict[str, Any])
async def evolution_drills_run(
    http_request: Request,
    body: Optional[Dict[str, Any]] = Body(default=None),
):
    """执行 HG→Canary→Rollback 演练并落 EV19 证据。

    Args:
        http_request: HTTP 请求。
        body: candidate_id / persist_evidence。
    """
    from core.api.core_facade import run_digital_human_evolution_rollback_drill

    payload = body if isinstance(body, dict) else {}
    actor0 = actor_from_http(http_request, payload)
    actor = str(payload.get("actor") or actor0.get("actor_id") or "drill-operator")
    persist = payload.get("persist_evidence", True)
    if isinstance(persist, str):
        persist = persist.strip().lower() in ("1", "true", "yes", "on")
    candidate_id = str(payload.get("candidate_id") or "")
    out = run_digital_human_evolution_rollback_drill(
        candidate_id=candidate_id,
        actor=actor,
        persist_evidence=bool(persist),
    )
    # 为什么：默认路径 — evolution drills run 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(candidate_id or "evo-drill")
        note_external_resume(
            sid,
            source="digital_human.evolution.drills_run",
            run_id=sid,
            extra={"actor": actor},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on digital_human.evolution.drills_run",
            exc_info=True,
        )
    return out


@router.get("/digital-human/evolution/production-auth", response_model=Dict[str, Any])
async def evolution_production_auth_list(limit: int = Query(50, ge=1, le=200)):
    """列出 production_write 授权（EV12）。

    Args:
        limit: 条数上限。
    """
    from core.api.core_facade import list_digital_human_production_write_auths

    rows = list_digital_human_production_write_auths(limit=limit)
    return {"ok": True, "auths": rows, "e5_claimed": False, "production_write": False}


@router.post("/digital-human/evolution/production-auth", response_model=Dict[str, Any])
async def evolution_production_auth_issue(
    http_request: Request,
    body: Optional[Dict[str, Any]] = Body(default=None),
):
    """签发短时 production_write 授权（Neg-PW 前置）。

    Args:
        http_request: HTTP 请求。
        body: scope/reason/candidate_id/skill_name/ttl_sec 等。
    """
    from core.api.core_facade import issue_digital_human_production_write_auth

    payload = body if isinstance(body, dict) else {}
    actor0 = actor_from_http(http_request, payload)
    actor = str(payload.get("actor") or actor0.get("actor_id") or "security-oncall")
    return issue_digital_human_production_write_auth(
        actor=actor,
        scope=str(payload.get("scope") or "canary_global_router"),
        candidate_id=str(payload.get("candidate_id") or ""),
        skill_name=str(payload.get("skill_name") or ""),
        genome_id=str(payload.get("genome_id") or ""),
        reason=str(payload.get("reason") or ""),
        expires_at=int(payload.get("expires_at") or 0),
        ttl_sec=int(payload.get("ttl_sec") or 3600),
        security_veto_actor=str(payload.get("security_veto_actor") or ""),
    )


@router.post("/digital-human/evolution/stub-host/journey", response_model=Dict[str, Any])
async def evolution_stub_host_journey():
    """假宿主三端口最小旅程（EV14 切片；非第二宿主认证）。"""
    from core.api.core_facade import run_evo_stub_host_journey

    return run_evo_stub_host_journey()


@router.post("/digital-human/evolution/negatives/run", response_model=Dict[str, Any])
async def evolution_negatives_run():
    """跑附录 N.2 负向用例套件（不宣称 core_ready / certified）。"""
    from core.api.core_facade import (
        evaluate_evo_system_negatives_gate_facade,
        run_evo_system_negatives_suite_facade,
    )

    suite = run_evo_system_negatives_suite_facade()
    gate = evaluate_evo_system_negatives_gate_facade(suite)
    return {"ok": bool(suite.get("ok")), "suite": suite, "gate": gate, "e5_claimed": False}


@router.get("/digital-human/evolution/core-approval", response_model=Dict[str, Any])
async def evolution_core_approval_status():
    """实现侧 core_ready 批准文书只读（≠ 负向套件回执字段）。"""
    from core.api.core_facade import get_evo_core_approval_status_facade

    return get_evo_core_approval_status_facade()


@router.post(
    "/digital-human/evolution/proposals/{proposal_id}/decide",
    response_model=Dict[str, Any],
)
async def evolution_decide(
    proposal_id: str,
    http_request: Request,
    body: Optional[Dict[str, Any]] = Body(default=None),
):
    """批准或拒绝待批进化提案。

    Args:
        proposal_id: 提案 id。
        http_request: HTTP 请求（身份门）。
        body: decision=approve|reject；可选 reason/apply。
    """
    from core.api.core_facade import decide_digital_human_evolution_proposal

    payload = body if isinstance(body, dict) else {}
    actor0 = actor_from_http(http_request, payload)
    actor = str(actor0.get("actor_id") or payload.get("actor") or "user")
    decision = str(payload.get("decision") or "").strip().lower()
    reason = str(payload.get("reason") or "")
    apply = payload.get("apply", True)
    if isinstance(apply, str):
        apply = apply.strip().lower() in ("1", "true", "yes", "on")
    out = decide_digital_human_evolution_proposal(
        decision=decision,
        proposal_id=proposal_id,
        actor=actor,
        apply=bool(apply),
        reason=reason,
    )
    # 为什么：默认路径 — evolution decide 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(proposal_id)
        note_external_resume(
            sid,
            source="digital_human.evolution.decide",
            run_id=sid,
            extra={"decision": decision, "actor": actor},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on digital_human.evolution.decide",
            exc_info=True,
        )
    return out


@router.post(
    "/digital-human/evolution/proposals/{proposal_id}/rollback",
    response_model=Dict[str, Any],
)
async def evolution_rollback(
    proposal_id: str,
    http_request: Request,
    body: Optional[Dict[str, Any]] = Body(default=None),
):
    """回滚已应用/已批准提案（有界撤销）。

    Args:
        proposal_id: 提案 id。
        http_request: HTTP 请求（身份门）。
        body: 可选 reason/actor。
    """
    from core.api.core_facade import rollback_digital_human_evolution_proposal

    payload = body if isinstance(body, dict) else {}
    actor0 = actor_from_http(http_request, payload)
    actor = str(actor0.get("actor_id") or payload.get("actor") or "user")
    reason = str(payload.get("reason") or "")
    out = rollback_digital_human_evolution_proposal(
        proposal_id=proposal_id,
        actor=actor,
        reason=reason,
    )
    # 为什么：默认路径 — evolution rollback 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(proposal_id)
        note_external_resume(
            sid,
            source="digital_human.evolution.rollback",
            run_id=sid,
            extra={"actor": actor},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on digital_human.evolution.rollback",
            exc_info=True,
        )
    return out
