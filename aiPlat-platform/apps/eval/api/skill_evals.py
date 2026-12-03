"""Skill Eval API — thin HTTP over CoreFacade skill_eval_* (ARCH v1.1c)."""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Request

from core.api.deps import actor_from_http, rbac_guard
from apps.common_schemas import StatusResponse, ItemResponse

router = APIRouter()


def _map_ops_errors(exc: BaseException) -> HTTPException:
    if isinstance(exc, LookupError):
        msg = str(exc)
        if msg.startswith("skill_md_not_found:"):
            sid = msg.split(":", 1)[1]
            return HTTPException(
                status_code=404,
                detail={"code": "skill_md_not_found", "skill_id": sid},
            )
        return HTTPException(status_code=404, detail=msg)
    if isinstance(exc, ValueError):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=503, detail=str(exc))
    return HTTPException(status_code=500, detail=str(exc))


@router.post("/skill-evals/suites", response_model=StatusResponse)
async def upsert_skill_eval_suite(request: dict, http_request: Request):
    """upsert_skill_eval_suite。

    Args:
        request: request 参数。
        http_request: http_request 参数。
    """
    body = dict(request or {}) if isinstance(request, dict) else {}
    actor = actor_from_http(http_request, body)
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="update",
        resource_type="skill_eval",
        resource_id=str(body.get("suite_id") or "suite"),
        run_id=None,
    )
    if deny:
        return deny
    from core.api.core_facade import note_external_resume, skill_eval_upsert_suite

    try:
        out = await skill_eval_upsert_suite(body=body, actor=actor)
        # 为什么：默认路径 — skill_evals suite upsert 登记 Session
        try:
            import logging

            sid = str(
                body.get("suite_id")
                or (out or {}).get("suite_id")
                or (out or {}).get("id")
                or "skill-eval-suite"
            ) if isinstance(out, dict) else str(body.get("suite_id") or "skill-eval-suite")
            note_external_resume(
                sid,
                source="eval.skill_evals.suite.upsert",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on eval.skill_evals.suite.upsert",
                exc_info=True,
            )
        return out
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.post("/skill-evals/suites/ensure-builtin", response_model=ItemResponse)
async def ensure_builtin_skill_eval_suites(
    request: dict, http_request: Request
):
    """Idempotent seed: builtin_trigger_demo for Eval Skills empty-state.

    Args:
        request: request 参数。
        http_request: http_request 参数。
    """
    body = dict(request or {}) if isinstance(request, dict) else {}
    actor = actor_from_http(http_request, body)
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="update",
        resource_type="skill_eval",
        resource_id="builtin_trigger_demo",
        run_id=None,
    )
    if deny:
        return deny
    from core.api.core_facade import note_external_resume, skill_eval_ensure_builtin_suites

    tenant_id = str(body.get("tenant_id") or actor.get("tenant_id") or "eval-v1")
    try:
        out = await skill_eval_ensure_builtin_suites(tenant_id=tenant_id)
        # 为什么：默认路径 — skill_evals ensure-builtin 登记 Session
        try:
            import logging

            sid = str(tenant_id or "skill-eval-builtin")
            note_external_resume(
                sid,
                source="eval.skill_evals.suite.ensure_builtin",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on eval.skill_evals.suite.ensure_builtin",
                exc_info=True,
            )
        return {"data": out if isinstance(out, dict) else {"value": out}}
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.get("/skill-evals/preflight", response_model=ItemResponse)
async def skill_eval_preflight_api(
    tenant_id: Optional[str] = None,
    eval_kind: str = "trigger",
    mode: str = "heuristic",
):
    """Pre-run readiness: store / builtin / skill_manager|store_direct.

    Args:
        tenant_id: 租户 ID。
        eval_kind: eval_kind 参数。
        mode: 执行/评测模式。
    """
    from core.api.core_facade import skill_eval_preflight

    try:
        out = await skill_eval_preflight(
            tenant_id=tenant_id or "eval-v1",
            eval_kind=eval_kind,
            mode=mode,
        )
        return {"data": out if isinstance(out, dict) else {"value": out}}
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.get("/skill-evals/suites", response_model=ItemResponse)
async def list_skill_eval_suites(
    limit: int = 50, offset: int = 0, tenant_id: Optional[str] = None
):
    """列出 skill_eval_suites。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
        tenant_id: 租户 ID。
    """
    from core.api.core_facade import skill_eval_list_suites

    try:
        out = await skill_eval_list_suites(
            limit=limit, offset=offset, tenant_id=tenant_id
        )
        # ItemResponse expects {data: ...}; facade returns {items,total,...}.
        return {"data": out if isinstance(out, dict) else {"value": out}}
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.get("/skill-evals/suites/{suite_id}", response_model=ItemResponse)
async def get_skill_eval_suite(suite_id: str):
    """获取 skill_eval_suite。

    Args:
        suite_id: 套件 ID。
    """
    from core.api.core_facade import skill_eval_get_suite

    try:
        out = await skill_eval_get_suite(suite_id=suite_id)
        return {"data": out if isinstance(out, dict) else {"value": out}}
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.delete("/skill-evals/suites/{suite_id}", response_model=StatusResponse)
async def delete_skill_eval_suite(suite_id: str, http_request: Request):
    """删除 skill_eval_suite。

    Args:
        suite_id: 套件 ID。
        http_request: http_request 参数。
    """
    deny = await rbac_guard(
        http_request=http_request,
        payload={},
        action="delete",
        resource_type="skill_eval",
        resource_id=str(suite_id),
        run_id=None,
    )
    if deny:
        return deny
    from core.api.core_facade import note_external_resume, skill_eval_delete_suite

    try:
        out = await skill_eval_delete_suite(suite_id=suite_id)
        # 为什么：默认路径 — skill_evals suite delete 登记 Session
        try:
            import logging

            sid = str(suite_id)
            note_external_resume(
                sid,
                source="eval.skill_evals.suite.delete",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on eval.skill_evals.suite.delete",
                exc_info=True,
            )
        return out
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.post("/skill-evals/suites/{suite_id}/run", response_model=ItemResponse)
async def run_skill_eval_suite(suite_id: str, request: dict, http_request: Request):
    """执行 skill_eval_suite。

    Args:
        suite_id: 套件 ID。
        request: request 参数。
        http_request: http_request 参数。
    """
    body = dict(request or {}) if isinstance(request, dict) else {}
    actor = actor_from_http(http_request, body)
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="execute",
        resource_type="skill_eval",
        resource_id=str(suite_id),
        run_id=None,
    )
    if deny:
        return deny
    from core.api.core_facade import skill_eval_run_suite

    try:
        out = await skill_eval_run_suite(
            suite_id=suite_id, body=body, actor=actor
        )
        # 为什么：默认路径 — skill eval suite run 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            sid = str(
                body.get("session_id")
                or f"skill-eval-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="eval.skill_suite.run",
                run_id=str(
                    (out or {}).get("run_id")
                    if isinstance(out, dict)
                    else ""
                ),
                extra={"suite_id": str(suite_id)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on eval.skill_suite.run",
                exc_info=True,
            )
        # Preserve run_id / runtime_tier (StatusResponse would strip extras).
        return {"data": out if isinstance(out, dict) else {"value": out}}
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.get("/skill-evals/runs/{run_id}", response_model=ItemResponse)
async def get_skill_eval_run(run_id: str):
    """获取 skill_eval_run。

    Args:
        run_id: 运行 ID。
    """
    from core.api.core_facade import skill_eval_get_run

    try:
        out = await skill_eval_get_run(run_id=run_id)
        return {"data": out if isinstance(out, dict) else {"value": out}}
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.get("/skill-evals/runs/{run_id}/results", response_model=ItemResponse)
async def list_skill_eval_results(run_id: str, limit: int = 200, offset: int = 0):
    """列出 skill_eval_results。

    Args:
        run_id: 运行 ID。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    from core.api.core_facade import skill_eval_list_results

    try:
        out = await skill_eval_list_results(
            run_id=run_id, limit=limit, offset=offset
        )
        return {"data": out if isinstance(out, dict) else {"value": out}}
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.post("/skill-evals/runs/{run_id}/suggest", response_model=StatusResponse)
async def suggest_trigger_improvements(
    run_id: str, request: dict, http_request: Request
):
    """suggest_trigger_improvements。

    Args:
        run_id: 运行 ID。
        request: request 参数。
        http_request: http_request 参数。
    """
    body = dict(request or {}) if isinstance(request, dict) else {}
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="read",
        resource_type="skill_eval",
        resource_id=str(run_id),
        run_id=None,
    )
    if deny:
        return deny
    from core.api.core_facade import skill_eval_suggest

    try:
        out = await skill_eval_suggest(run_id=run_id, body=body)
        # 为什么：默认路径 — skill_eval suggest 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(run_id)
            note_external_resume(
                sid,
                source="eval.skill_evals.suggest",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on eval.skill_evals.suggest",
                exc_info=True,
            )
        return out
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.post(
    "/skill-evals/suites/{suite_id}/apply-suggestion", response_model=StatusResponse
)
async def apply_skill_eval_suggestion(
    suite_id: str, request: dict, http_request: Request
):
    """apply_skill_eval_suggestion。

    Args:
        suite_id: 套件 ID。
        request: request 参数。
        http_request: http_request 参数。
    """
    body = dict(request or {}) if isinstance(request, dict) else {}
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="update",
        resource_type="skill_eval",
        resource_id=str(suite_id),
        run_id=None,
    )
    if deny:
        return deny
    from core.api.core_facade import skill_eval_apply_suggestion, note_external_resume

    try:
        out = await skill_eval_apply_suggestion(suite_id=suite_id, body=body)
        # 为什么：默认路径 — skill_eval apply suggestion 登记 Session
        try:
            sid = str(body.get("session_id") or body.get("run_id") or suite_id)
            note_external_resume(
                sid,
                source="eval.skill_evals.apply_suggestion",
                run_id=str(body.get("run_id") or suite_id),
                extra={"suite_id": str(suite_id)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on eval.skill_evals.apply_suggestion",
                exc_info=True,
            )
        return out
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.post(
    "/skill-evals/suites/{suite_id}/apply-skill-suggestion",
    response_model=StatusResponse,
)
async def apply_skill_md_suggestion(
    suite_id: str, request: dict, http_request: Request
):
    """apply_skill_md_suggestion。

    Args:
        suite_id: 套件 ID。
        request: request 参数。
        http_request: http_request 参数。
    """
    body = dict(request or {}) if isinstance(request, dict) else {}
    actor = actor_from_http(http_request, body)
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="update",
        resource_type="skill_eval",
        resource_id=str(suite_id),
        run_id=None,
    )
    if deny:
        return deny
    from core.api.core_facade import skill_eval_apply_skill_md, note_external_resume

    try:
        out = await skill_eval_apply_skill_md(
            suite_id=suite_id, body=body, actor=actor
        )
        # 为什么：默认路径 — skill_eval apply skill.md suggestion 登记 Session
        try:
            sid = str(body.get("session_id") or body.get("run_id") or suite_id)
            note_external_resume(
                sid,
                source="eval.skill_evals.apply_skill_md",
                run_id=str(body.get("run_id") or suite_id),
                extra={"suite_id": str(suite_id)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on eval.skill_evals.apply_skill_md",
                exc_info=True,
            )
        return out
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.post("/skill-evals/compare", response_model=StatusResponse)
async def compare_skill_eval_runs(request: dict, http_request: Request):
    """compare_skill_eval_runs。

    Args:
        request: request 参数。
        http_request: http_request 参数。
    """
    body = dict(request or {}) if isinstance(request, dict) else {}
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="read",
        resource_type="skill_eval",
        resource_id="compare",
        run_id=None,
    )
    if deny:
        return deny
    from core.api.core_facade import skill_eval_compare

    try:
        out = await skill_eval_compare(body=body)
        # 为什么：默认路径 — skill_eval compare 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(
                body.get("run_id_a")
                or body.get("run_id")
                or body.get("left_run_id")
                or "skill-eval-compare"
            )
            note_external_resume(
                sid,
                source="eval.skill_evals.compare",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on eval.skill_evals.compare",
                exc_info=True,
            )
        return out
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


@router.post(
    "/skill-evals/suites/{suite_id}/jobs/create", response_model=StatusResponse
)
async def create_skill_eval_job(
    suite_id: str, request: dict, http_request: Request
):
    """创建 skill_eval_job。

    Args:
        suite_id: 套件 ID。
        request: request 参数。
        http_request: http_request 参数。
    """
    body = dict(request or {}) if isinstance(request, dict) else {}
    actor = actor_from_http(http_request, body)
    deny = await rbac_guard(
        http_request=http_request,
        payload=body,
        action="update",
        resource_type="job",
        resource_id=f"skill_eval:{suite_id}",
        run_id=None,
    )
    if deny:
        return deny
    from core.api.core_facade import note_external_resume, skill_eval_create_job

    try:
        out = await skill_eval_create_job(
            suite_id=suite_id, body=body, actor=actor
        )
        # 为什么：默认路径 — skill_evals job create 登记 Session
        try:
            import logging

            sid = str(
                suite_id
                or (out or {}).get("job_id")
                or (out or {}).get("id")
                or "skill-eval-job"
            ) if isinstance(out, dict) else str(suite_id or "skill-eval-job")
            note_external_resume(
                sid,
                source="eval.skill_evals.job.create",
                run_id=sid,
                extra={"suite_id": str(suite_id)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on eval.skill_evals.job.create",
                exc_info=True,
            )
        return out
    except Exception as exc:
        raise _map_ops_errors(exc) from exc


__all__ = ["router"]
