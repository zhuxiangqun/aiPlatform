"""routing_observability：评测服务模块。

职责：见同目录 README / 调用方。
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from core.api.core_facade import get_kernel_runtime  # P0-A2: 经 CoreFacade
from core.api.core_facade import KernelRuntime  # P0-A2: 经 CoreFacade
RuntimeDep = Optional[KernelRuntime]
from core.observability.routing_service import (
    routing_explain_events,
    routing_metric_tags,
    routing_metrics,
    routing_replay,
    skill_routing_funnel,
)


router = APIRouter()

def _store():
    rt = get_kernel_runtime()
    return getattr(rt, "execution_store", None) if rt else None


@router.get("/workspace/skills/observability/routing-funnel", response_model=Dict[str, Any])
async def workspace_routing_funnel(
    tenant_id: Optional[str] = None,
    since_hours: int = 24,
    limit: int = 20000,
    coding_policy_profile: Optional[str] = None,
) -> Dict[str, Any]:
    """workspace_routing_funnel。

    Args:
        tenant_id: 租户 ID。
        since_hours: since_hours 参数。
        limit: 返回条数上限。
        coding_policy_profile: coding_policy_profile 参数。
    """
    return {
        "status": "ok",
        **(
            await skill_routing_funnel(
                store=_store(),
                tenant_id=tenant_id,
                since_hours=since_hours,
                limit=limit,
                coding_policy_profile=coding_policy_profile,
            )
        ),
    }


@router.get("/workspace/skills/observability/routing-explain", response_model=Dict[str, Any])
async def workspace_routing_explain(
    tenant_id: Optional[str] = None,
    since_hours: int = 24,
    limit: int = 500,
    skill_id: Optional[str] = None,
    selected_kind: Optional[str] = None,
    coding_policy_profile: Optional[str] = None,
) -> Dict[str, Any]:
    """workspace_routing_explain。

    Args:
        tenant_id: 租户 ID。
        since_hours: since_hours 参数。
        limit: 返回条数上限。
        skill_id: skill 标识。
        selected_kind: selected_kind 参数。
        coding_policy_profile: coding_policy_profile 参数。
    """
    return {
        "status": "ok",
        **(
            await routing_explain_events(
                store=_store(),
                tenant_id=tenant_id,
                since_hours=since_hours,
                limit=limit,
                skill_id=skill_id,
                selected_kind=selected_kind,
                coding_policy_profile=coding_policy_profile,
            )
        ),
    }


@router.get("/workspace/skills/observability/routing-replay", response_model=Dict[str, Any])
async def workspace_routing_replay(
    routing_decision_id: str,
    tenant_id: Optional[str] = None,
    since_hours: int = 24,
    limit: int = 2000,
    coding_policy_profile: Optional[str] = None,
) -> Dict[str, Any]:
    """workspace_routing_replay。

    Args:
        routing_decision_id: routing_decision 标识。
        tenant_id: 租户 ID。
        since_hours: since_hours 参数。
        limit: 返回条数上限。
        coding_policy_profile: coding_policy_profile 参数。
    """
    return {
        "status": "ok",
        **(
            await routing_replay(
                store=_store(),
                tenant_id=tenant_id,
                routing_decision_id=routing_decision_id,
                since_hours=since_hours,
                limit=limit,
                coding_policy_profile=coding_policy_profile,
            )
        ),
    }


@router.get("/workspace/skills/observability/routing-metrics", response_model=Dict[str, Any])
async def workspace_routing_metrics(
    tenant_id: Optional[str] = None,
    since_hours: int = 24,
    bucket_minutes: int = 60,
    skill_id: Optional[str] = None,
    coding_policy_profile: Optional[str] = None,
    limit: int = 20000,
) -> Dict[str, Any]:
    """workspace_routing_metrics。

    Args:
        tenant_id: 租户 ID。
        since_hours: since_hours 参数。
        bucket_minutes: bucket_minutes 参数。
        skill_id: skill 标识。
        coding_policy_profile: coding_policy_profile 参数。
        limit: 返回条数上限。
    """
    return {
        "status": "ok",
        **(
            await routing_metrics(
                store=_store(),
                tenant_id=tenant_id,
                since_hours=since_hours,
                bucket_minutes=bucket_minutes,
                skill_id=skill_id,
                scope="workspace",
                coding_policy_profile=coding_policy_profile,
                limit=limit,
            )
        ),
    }


@router.get("/workspace/skills/observability/routing-metrics/tags", response_model=Dict[str, Any])
async def workspace_routing_metric_tags() -> Dict[str, Any]:
    """workspace_routing_metric_tags。
    """
    return {"status": "ok", **routing_metric_tags()}


@router.get("/skills/observability/routing-funnel", response_model=Dict[str, Any])
async def engine_routing_funnel(
    tenant_id: Optional[str] = None,
    since_hours: int = 24,
    limit: int = 20000,
    coding_policy_profile: Optional[str] = None,
) -> Dict[str, Any]:
    """engine_routing_funnel。

    Args:
        tenant_id: 租户 ID。
        since_hours: since_hours 参数。
        limit: 返回条数上限。
        coding_policy_profile: coding_policy_profile 参数。
    """
    return {
        "status": "ok",
        **(
            await skill_routing_funnel(
                store=_store(),
                tenant_id=tenant_id,
                since_hours=since_hours,
                limit=limit,
                coding_policy_profile=coding_policy_profile,
            )
        ),
    }


@router.get("/skills/observability/routing-explain", response_model=Dict[str, Any])
async def engine_routing_explain(
    tenant_id: Optional[str] = None,
    since_hours: int = 24,
    limit: int = 500,
    skill_id: Optional[str] = None,
    selected_kind: Optional[str] = None,
    coding_policy_profile: Optional[str] = None,
) -> Dict[str, Any]:
    """engine_routing_explain。

    Args:
        tenant_id: 租户 ID。
        since_hours: since_hours 参数。
        limit: 返回条数上限。
        skill_id: skill 标识。
        selected_kind: selected_kind 参数。
        coding_policy_profile: coding_policy_profile 参数。
    """
    return {
        "status": "ok",
        **(
            await routing_explain_events(
                store=_store(),
                tenant_id=tenant_id,
                since_hours=since_hours,
                limit=limit,
                skill_id=skill_id,
                selected_kind=selected_kind,
                coding_policy_profile=coding_policy_profile,
            )
        ),
    }


@router.get("/skills/observability/routing-replay", response_model=Dict[str, Any])
async def engine_routing_replay(
    routing_decision_id: str,
    tenant_id: Optional[str] = None,
    since_hours: int = 24,
    limit: int = 2000,
    coding_policy_profile: Optional[str] = None,
) -> Dict[str, Any]:
    """engine_routing_replay。

    Args:
        routing_decision_id: routing_decision 标识。
        tenant_id: 租户 ID。
        since_hours: since_hours 参数。
        limit: 返回条数上限。
        coding_policy_profile: coding_policy_profile 参数。
    """
    return {
        "status": "ok",
        **(
            await routing_replay(
                store=_store(),
                tenant_id=tenant_id,
                routing_decision_id=routing_decision_id,
                since_hours=since_hours,
                limit=limit,
                coding_policy_profile=coding_policy_profile,
            )
        ),
    }


@router.get("/skills/observability/routing-metrics", response_model=Dict[str, Any])
async def engine_routing_metrics(
    tenant_id: Optional[str] = None,
    since_hours: int = 24,
    bucket_minutes: int = 60,
    skill_id: Optional[str] = None,
    coding_policy_profile: Optional[str] = None,
    limit: int = 20000,
) -> Dict[str, Any]:
    """engine_routing_metrics。

    Args:
        tenant_id: 租户 ID。
        since_hours: since_hours 参数。
        bucket_minutes: bucket_minutes 参数。
        skill_id: skill 标识。
        coding_policy_profile: coding_policy_profile 参数。
        limit: 返回条数上限。
    """
    return {
        "status": "ok",
        **(
            await routing_metrics(
                store=_store(),
                tenant_id=tenant_id,
                since_hours=since_hours,
                bucket_minutes=bucket_minutes,
                skill_id=skill_id,
                scope="engine",
                coding_policy_profile=coding_policy_profile,
                limit=limit,
            )
        ),
    }


@router.post("/routing/learn", response_model=Dict[str, Any])
async def apply_routing_learning(rt: RuntimeDep = None):
    """Analyze routing strict_eval events and adjust per-skill routing weights.

    Args:
        rt: rt 参数。
    """
    try:
        from core.harness.routing.skill_routing import apply_learned_weights
        from core.api.core_facade import get_all_weights, note_external_resume  # P0-A2: 经 CoreFacade
        result = apply_learned_weights()
        result["weights"] = get_all_weights()
        # 为什么：默认路径 — routing learn apply 登记 Session
        try:
            import logging

            sid = "routing-learn"
            note_external_resume(
                sid,
                source="routing.learn.apply",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on routing.learn.apply",
                exc_info=True,
            )
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Routing learning failed: {e}")


@router.get("/skills/observability/routing-metrics/tags", response_model=Dict[str, Any])
async def engine_routing_metric_tags() -> Dict[str, Any]:
    """engine_routing_metric_tags。
    """
    return {"status": "ok", **routing_metric_tags()}
