"""EVAL_V1 E2 — thin CRUD / migrate over EvalStore (canonical under /eval).

A3-local: when AIPLAT_EVAL_SERVICE_URL is set, healthz/reports proxy to
standalone :8010. Sets list/create/get stay on Core cohost so they share
the same EvalStore as /store/tasks (UI maintenance). process_split_authorized
stays false.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from auth.deps import require_auth
from apps.common_schemas import ItemResponse
from apps.eval.api.eval_upstream import proxy_eval_store, proxy_status

router = APIRouter(prefix="/store", tags=["eval-store"])


@router.get("/upstream-status", response_model=ItemResponse)
async def store_upstream_status(
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """store_upstream_status。

    Args:
        _auth: _auth 参数。
    """
    return {"data": proxy_status()}


@router.get("/healthz", response_model=ItemResponse)
async def store_health(
    request: Request,
    tenant_id: str = "",
    _auth: str = Depends(require_auth),
) -> Union[Dict[str, Any], Response]:
    """store_health。

    Args:
        request: request 参数。
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    proxied = await proxy_eval_store(request, path="/store/healthz")
    if proxied is not None:
        return proxied
    from core.api.core_facade import eval_store_health

    return {"data": eval_store_health(tenant_id=tenant_id)}


@router.get("/sets", response_model=ItemResponse)
async def list_sets(
    request: Request,
    tenant_id: str = "",
    limit: int = Query(100, ge=1, le=1000),
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    # Sets + tasks share Core EvalStore. Do not proxy to :8010 — package store
    # has no task CRUD; dual-write would break Eval Center maintenance UI.
    """列出 sets。

    Args:
        request: request 参数。
        tenant_id: 租户 ID。
        limit: 返回条数上限。
        _auth: _auth 参数。
    """
    _ = request
    from core.api.core_facade import eval_store_list_sets

    items = eval_store_list_sets(tenant_id=tenant_id, limit=limit)
    return {"data": {"items": items, "total": len(items)}}


@router.post("/sets", response_model=ItemResponse)
async def create_set(
    request: Request,
    body: Dict[str, Any],
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    # Same cohost store as POST /store/tasks (see list_sets).
    """创建 set。

    Args:
        request: request 参数。
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    _ = request
    from core.api.core_facade import eval_store_create_set

    row = eval_store_create_set(
        name=str(body.get("name") or "untitled"),
        version=str(body.get("version") or "0"),
        split=str(body.get("split") or "dev"),
        meta=body.get("meta") if isinstance(body.get("meta"), dict) else None,
        set_id=str(body.get("id") or "") or None,
        tenant_id=str(body.get("tenant_id") or ""),
    )
    # 为什么：默认路径 — eval store create_set 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str((row or {}).get("id") or body.get("id") or body.get("name") or "eval-set")
        note_external_resume(
            sid,
            source="eval.store.create_set",
            run_id=sid,
            extra={"tenant_id": str(body.get("tenant_id") or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.create_set",
            exc_info=True,
        )
    return {"data": row}


@router.get("/sets/{set_id}", response_model=ItemResponse)
async def get_set(
    request: Request,
    set_id: str,
    tenant_id: str = "",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """获取 set。

    Args:
        request: request 参数。
        set_id: set 标识。
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    _ = request
    from core.api.core_facade import eval_store_get_set

    row = eval_store_get_set(set_id, tenant_id=tenant_id)
    return {"data": row or {"error": "not_found", "id": set_id}}


@router.get("/tasks", response_model=ItemResponse)
async def list_tasks(
    set_id: str = "",
    tenant_id: str = "",
    limit: int = Query(500, ge=1, le=5000),
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """列出 tasks。

    Args:
        set_id: set 标识。
        tenant_id: 租户 ID。
        limit: 返回条数上限。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_store_list_tasks

    items = eval_store_list_tasks(set_id=set_id, tenant_id=tenant_id, limit=limit)
    return {"data": {"items": items, "total": len(items)}}


@router.post("/tasks", response_model=ItemResponse)
async def create_task(
    body: Dict[str, Any],
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """创建 task。

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_store_create_task

    try:
        row = eval_store_create_task(
            set_id=str(body.get("set_id") or ""),
            input_data=body.get("input") if isinstance(body.get("input"), dict) else None,
            expected=body.get("expected") if isinstance(body.get("expected"), dict) else None,
            rubric=body.get("rubric") if isinstance(body.get("rubric"), dict) else None,
            tags=body.get("tags") if isinstance(body.get("tags"), list) else None,
            hard_negative=bool(body.get("hard_negative")),
            source=str(body.get("source") or ""),
            task_id=str(body.get("id") or "") or None,
            tenant_id=str(body.get("tenant_id") or ""),
        )
    except ValueError as e:
        return {"data": {"ok": False, "error": str(e)}}
    # 为什么：默认路径 — eval store create_task 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(
            (row or {}).get("id")
            or body.get("id")
            or body.get("set_id")
            or "eval-task"
        )
        note_external_resume(
            sid,
            source="eval.store.create_task",
            run_id=sid,
            extra={
                "set_id": str(body.get("set_id") or ""),
                "tenant_id": str(body.get("tenant_id") or ""),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.create_task",
            exc_info=True,
        )
    return {"data": row}


@router.post("/migrate/code-review-gold", response_model=ItemResponse)
async def migrate_code_review_gold(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Import code-review-gold YAML → eval_sets + eval_tasks (idempotent).

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_store_import_code_review_gold

    body = body or {}
    try:
        out = eval_store_import_code_review_gold(
            gold_dir=str(body.get("gold_dir") or "") or None,
            tenant_id=str(body.get("tenant_id") or ""),
            set_name=str(body.get("set_name") or "code-review-gold"),
            set_version=str(body.get("set_version") or "v0-seed"),
        )
    except FileNotFoundError as e:
        return {"data": {"ok": False, "error": str(e)}}
    # 为什么：默认路径 — code-review-gold migrate 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.get("set_name") or "code-review-gold")
        note_external_resume(
            sid,
            source="eval.store.migrate_code_review_gold",
            run_id=sid,
            extra={"tenant_id": str(body.get("tenant_id") or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.migrate_code_review_gold",
            exc_info=True,
        )
    return {"data": out}


@router.post("/bootstrap-e3", response_model=ItemResponse)
async def bootstrap_e3(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """EVAL_V1 E3: import ≥15 gold tasks + open solo review label queue.

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_bootstrap_e3_gold

    body = body or {}
    try:
        out = eval_bootstrap_e3_gold(
            tenant_id=str(body.get("tenant_id") or "eval-v1"),
            gold_dir=str(body.get("gold_dir") or "") or None,
            annotator=str(body.get("annotator") or "solo_reviewer"),
        )
    except FileNotFoundError as e:
        return {"data": {"ok": False, "error": str(e)}}
    # 为什么：默认路径 — eval bootstrap-e3 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.get("tenant_id") or "eval-v1")
        note_external_resume(
            sid,
            source="eval.store.bootstrap_e3",
            run_id=sid,
            extra={"annotator": str(body.get("annotator") or "solo_reviewer")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.bootstrap_e3",
            exc_info=True,
        )
    return {"data": out}


@router.get("/e3-status", response_model=ItemResponse)
async def get_e3_status(
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """获取 e3_status。

    Args:
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_e3_status

    return {"data": eval_e3_status(tenant_id=tenant_id)}


@router.get("/judges", response_model=ItemResponse)
async def list_judges(
    tenant_id: str = "eval-v1",
    limit: int = Query(50, ge=1, le=200),
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """列出 judges。

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_list_judges

    items = eval_list_judges(tenant_id=tenant_id, limit=limit)
    return {"data": {"items": items, "total": len(items)}}


@router.post("/calibrate-e4", response_model=ItemResponse)
async def calibrate_e4(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """EVAL_V1 E4: judge v1 k-repeat calibration report (not an accuracy claim).

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_run_e4_calibration

    body = body or {}
    try:
        out = eval_run_e4_calibration(
            tenant_id=str(body.get("tenant_id") or "eval-v1"),
            set_id=str(body.get("set_id") or ""),
            k=int(body.get("k") or 3),
            limit=int(body.get("limit") or 500),
        )
    except ValueError as e:
        return {"data": {"ok": False, "error": str(e)}}
    # 为什么：默认路径 — eval calibrate-e4 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.get("set_id") or body.get("tenant_id") or "eval-v1")
        note_external_resume(
            sid,
            source="eval.store.calibrate_e4",
            run_id=sid,
            extra={"tenant_id": str(body.get("tenant_id") or "eval-v1")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.calibrate_e4",
            exc_info=True,
        )
    return {"data": out}


@router.post("/gate-e5", response_model=ItemResponse)
async def gate_e5(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """EVAL_V1 E5: local engineering gate (pr/nightly/release); not accuracy/G2a claim.

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_run_e5_gate

    body = body or {}
    limit_raw = body.get("limit")
    limit = int(limit_raw) if limit_raw is not None and str(limit_raw) != "" else None
    try:
        out = eval_run_e5_gate(
            mode=str(body.get("mode") or "pr"),
            tenant_id=str(body.get("tenant_id") or "eval-v1"),
            set_id=str(body.get("set_id") or ""),
            baseline=str(body.get("baseline") or "gold"),
            candidate=str(body.get("candidate") or "local"),
            limit=limit,
        )
    except ValueError as e:
        return {"data": {"ok": False, "error": str(e)}}
    # 为什么：默认路径 — eval gate-e5 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.get("set_id") or body.get("tenant_id") or "eval-v1")
        note_external_resume(
            sid,
            source="eval.store.gate_e5",
            run_id=sid,
            extra={
                "mode": str(body.get("mode") or "pr"),
                "tenant_id": str(body.get("tenant_id") or "eval-v1"),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.gate_e5",
            exc_info=True,
        )
    return {"data": out}


@router.get("/g2a-status", response_model=ItemResponse)
async def get_g2a_status(
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """获取 g2a_status。

    Args:
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_g2a_status

    return {"data": eval_g2a_status(tenant_id=tenant_id)}


@router.get("/review-queue", response_model=ItemResponse)
async def get_review_queue(
    tenant_id: str = "eval-v1",
    annotator: str = "solo_reviewer",
    limit: int = Query(100, ge=1, le=500),
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """获取 review_queue。

    Args:
        tenant_id: 租户 ID。
        annotator: annotator 参数。
        limit: 返回条数上限。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_list_review_queue

    return {
        "data": eval_list_review_queue(
            tenant_id=tenant_id, annotator=annotator, limit=limit
        )
    }


@router.post("/review-queue/preannotate", response_model=ItemResponse)
async def preannotate_queue(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """AI pre-annotation only — does not adjudicate (D5).

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_preannotate_review_queue

    body = body or {}
    try:
        out = eval_preannotate_review_queue(
            tenant_id=str(body.get("tenant_id") or "eval-v1"),
            annotator=str(body.get("annotator") or "solo_reviewer"),
            limit=int(body.get("limit") or 500),
        )
    except ValueError as e:
        return {"data": {"ok": False, "error": str(e)}}
    # 为什么：默认路径 — eval review-queue preannotate 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.get("tenant_id") or "eval-v1")
        note_external_resume(
            sid,
            source="eval.store.preannotate",
            run_id=sid,
            extra={"annotator": str(body.get("annotator") or "solo_reviewer")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.preannotate",
            exc_info=True,
        )
    return {"data": out}


@router.post("/labels/{label_id}/adjudicate", response_model=ItemResponse)
async def adjudicate_label_api(
    label_id: str,
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Solo human adjudication (D5). Required before lock_v0 / G2a.

    Args:
        label_id: label 标识。
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_adjudicate_label

    body = body or {}
    if "pass" not in body and "passed" not in body:
        return {"data": {"ok": False, "error": "pass (bool) required"}}
    passed = body.get("pass") if "pass" in body else body.get("passed")
    try:
        out = eval_adjudicate_label(
            label_id,
            passed=bool(passed),
            notes=str(body.get("notes") or ""),
            rationale=str(body.get("rationale") or ""),
            tenant_id=str(body.get("tenant_id") or "eval-v1"),
        )
    except ValueError as e:
        return {"data": {"ok": False, "error": str(e)}}
    # 为什么：默认路径 — eval label adjudicate 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(label_id)
        note_external_resume(
            sid,
            source="eval.store.adjudicate",
            run_id=sid,
            extra={
                "passed": bool(passed),
                "tenant_id": str(body.get("tenant_id") or "eval-v1"),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.adjudicate",
            exc_info=True,
        )
    return {"data": out}


@router.post("/lock-v0", response_model=ItemResponse)
async def lock_v0_api(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Lock gold v0 when ≥30 tasks + ≥30 solo adjudicated. Not an accuracy claim.

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_lock_v0

    body = body or {}
    out = eval_lock_v0(tenant_id=str(body.get("tenant_id") or "eval-v1"))
    # 为什么：默认路径 — eval lock-v0 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.get("tenant_id") or "eval-v1")
        note_external_resume(
            sid,
            source="eval.store.lock_v0",
            run_id=sid,
            extra={"tenant_id": sid},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.lock_v0",
            exc_info=True,
        )
    return {"data": out}


@router.post("/gate-g2a", response_model=ItemResponse)
async def gate_g2a(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """EVAL_V1 G2a: local gate claim after v0 lock; accuracy_claim stays false.

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_run_g2a_gate

    body = body or {}
    limit_raw = body.get("limit")
    limit = int(limit_raw) if limit_raw is not None and str(limit_raw) != "" else None
    try:
        out = eval_run_g2a_gate(
            mode=str(body.get("mode") or "nightly"),
            tenant_id=str(body.get("tenant_id") or "eval-v1"),
            set_id=str(body.get("set_id") or ""),
            limit=limit,
        )
    except ValueError as e:
        return {"data": {"ok": False, "error": str(e)}}
    # 为什么：默认路径 — eval gate-g2a 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.get("set_id") or body.get("tenant_id") or "eval-v1")
        note_external_resume(
            sid,
            source="eval.store.gate_g2a",
            run_id=sid,
            extra={
                "mode": str(body.get("mode") or "nightly"),
                "tenant_id": str(body.get("tenant_id") or "eval-v1"),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.gate_g2a",
            exc_info=True,
        )
    return {"data": out}


@router.get("/g2b-status", response_model=ItemResponse)
async def get_g2b_status(
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """G2b pack facilitation status — accuracy_claim stays false.

    Args:
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_g2b_pack_status

    return {"data": eval_g2b_pack_status(tenant_id=tenant_id)}


@router.get("/method-track-status", response_model=ItemResponse)
async def get_method_track_status(
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Method-track catalog + Subject cross-check — claim stays false.

    Args:
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_method_track_status

    return {"data": eval_method_track_status()}


@router.get("/p1-regression-status", response_model=ItemResponse)
async def get_p1_regression_status(
    pack_kind: str = "",
    pack_status: str = "",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """P1 Regression readiness — quotas vs human purpose_ok; claim stays false.

    Args:
        pack_kind: pack_kind 参数。
        pack_status: pack_status 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_p1_regression_status

    return {
        "data": eval_p1_regression_status(
            pack_kind=pack_kind,
            pack_status=pack_status,
        )
    }


@router.get("/p4-status", response_model=ItemResponse)
async def get_p4_status(
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """P4 benchmark/holdout + judge engineering bar — claim stays false.

    Args:
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_p4_status

    return {"data": eval_p4_status()}


@router.get("/prompt-regression-status", response_model=ItemResponse)
async def get_prompt_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Prompt Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_prompt_regression_status

    return {
        "data": eval_prompt_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/workflow-regression-status", response_model=ItemResponse)
async def get_workflow_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Workflow Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_workflow_regression_status

    return {
        "data": eval_workflow_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/model-regression-status", response_model=ItemResponse)
async def get_model_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Model Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_model_regression_status

    return {
        "data": eval_model_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/tool-regression-status", response_model=ItemResponse)
async def get_tool_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Tool Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_tool_regression_status

    return {
        "data": eval_tool_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/session-regression-status", response_model=ItemResponse)
async def get_session_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Session Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_session_regression_status

    return {
        "data": eval_session_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/kb-regression-status", response_model=ItemResponse)
async def get_kb_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """KB Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_kb_regression_status

    return {
        "data": eval_kb_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/code-review-regression-status", response_model=ItemResponse)
async def get_code_review_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Code Review Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_code_review_regression_status

    return {
        "data": eval_code_review_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/xiaozhu-regression-status", response_model=ItemResponse)
async def get_xiaozhu_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """小朱 Subject 回归配额 vs bank — claim stays false。

    Args:
        draft_sample_limit: 每 cap draft 样本上限。
        _auth: 鉴权。
    """
    from core.api.core_facade import eval_xiaozhu_regression_status

    return {
        "data": eval_xiaozhu_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.post("/xiaozhu-capability-smoke", response_model=ItemResponse)
async def post_xiaozhu_capability_smoke(
    limit: int = 40,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """小朱 capability fixture smoke（不含 live holdout）。

    Args:
        limit: 最多 case 数。
        _auth: 鉴权。
    """
    from core.api.core_facade import eval_xiaozhu_capability_smoke

    return {"data": eval_xiaozhu_capability_smoke(limit=limit)}


@router.post("/xiaozhu-capability-live-smoke", response_model=ItemResponse)
async def post_xiaozhu_capability_live_smoke(
    limit: int = 4,
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """小朱薄 B：runtime=live holdout → generate_answer；≠准确率。

    Args:
        limit: 最多几题（硬顶 8）。
        tenant_id: 租户。
        _auth: 鉴权。
    """
    from core.api.core_facade import eval_xiaozhu_capability_live_smoke

    return {
        "data": eval_xiaozhu_capability_live_smoke(
            limit=limit,
            tenant_id=tenant_id,
        )
    }


@router.get("/xiaozhu-orientation-coverage-draft", response_model=ItemResponse)
async def get_xiaozhu_orientation_coverage_draft(
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """PURPOSE×意图槽缺口清单（只列缺，不自动灌题）。

    Args:
        _auth: 鉴权。
    """
    from core.api.core_facade import eval_xiaozhu_orientation_coverage_draft

    # 为什么：PAGE_PURPOSE/Layer A 权威在 management 前端；此处用高频 deep 路由种子列槽
    routes = [
        "/eval",
        "/alerts",
        "/diagnostics/fde",
        "/app/factory",
        "/workspace/agents",
        "/governance",
        "/knowledge/business",
    ]
    return {
        "data": eval_xiaozhu_orientation_coverage_draft(
            layer_a_routes=routes,
        )
    }


@router.get("/multi-agent-regression-status", response_model=ItemResponse)
async def get_multi_agent_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Multi-Agent Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_multi_agent_regression_status

    return {
        "data": eval_multi_agent_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/skill-regression-status", response_model=ItemResponse)
async def get_skill_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Skill Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_skill_regression_status

    return {
        "data": eval_skill_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/generated-app-regression-status", response_model=ItemResponse)
async def get_generated_app_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Generated-App Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_generated_app_regression_status

    return {
        "data": eval_generated_app_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/api-regression-status", response_model=ItemResponse)
async def get_api_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """API Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_api_regression_status

    return {
        "data": eval_api_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/dataset-regression-status", response_model=ItemResponse)
async def get_dataset_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Dataset Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_dataset_regression_status

    return {
        "data": eval_dataset_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/system-regression-status", response_model=ItemResponse)
async def get_system_regression_status(
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """System Subject regression quotas vs bank — claim stays false.

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_system_regression_status

    return {
        "data": eval_system_regression_status(
            draft_sample_limit=draft_sample_limit,
        )
    }


@router.get("/subject-regression-inventory", response_model=ItemResponse)
async def get_subject_regression_inventory(
    request: Request,
    draft_sample_limit: int = 5,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Cross-Subject regression honesty matrix — claim stays false.

    Args:
        request: request 参数。
        draft_sample_limit: draft_sample_limit 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_subject_regression_inventory

    # Fail-soft: read workspace header only (no harness import — platform→CoreFacade).
    wid = str(request.headers.get("X-Aiplat-Workspace-Id") or "").strip()
    if not wid:
        wid = str(request.query_params.get("workspace_id") or "").strip()

    return {
        "data": eval_subject_regression_inventory(
            draft_sample_limit=draft_sample_limit,
            workspace_id=wid,
            caller_workspace_id=wid,
        )
    }


@router.get("/content-purpose-ok", response_model=ItemResponse)
async def get_content_purpose_ok_inventory(
    subject_kind: str = "",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """ADR P1 content_purpose_ok audit — claim stays false.

    Args:
        subject_kind: subject_kind 参数。
        _auth: _auth 参数。
    """
    from core.api.core_facade import (
        eval_content_purpose_ok_for_subject,
        eval_content_purpose_ok_inventory,
    )

    kind = str(subject_kind or "").strip()
    if kind:
        return {"data": eval_content_purpose_ok_for_subject(kind)}
    return {"data": eval_content_purpose_ok_inventory()}


@router.get("/subject-suite-profiles", response_model=ItemResponse)
async def get_subject_suite_profile_inventory(
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """ADR P2 Subject Suite Profile discovery — claim stays false.

    Args:
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_subject_suite_profile_inventory

    return {"data": eval_subject_suite_profile_inventory()}


@router.get("/subject-kinds", response_model=ItemResponse)
async def get_subject_kinds(
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Registered EvalSubjectAdapter kinds (Agent/Prompt/…); not Methods.

    Args:
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_list_subject_kinds

    return {
        "data": {
            "subject_kinds": eval_list_subject_kinds(),
            "accuracy_claim": False,
            "claim_eligible": False,
        }
    }


@router.get("/g2b-l5-gap", response_model=ItemResponse)
async def get_g2b_l5_gap(
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """G2b L5 gap disclosure — accuracy_claim / authorize stay false.

    Args:
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_g2b_l5_gap_disclosure

    return {"data": eval_g2b_l5_gap_disclosure(tenant_id=tenant_id)}


@router.get("/g2b-claim-unlock", response_model=ItemResponse)
async def get_g2b_claim_unlock(
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """G2b claim unlock AND-gates — never flips accuracy_claim.

    Args:
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_g2b_claim_unlock_checklist

    return {"data": eval_g2b_claim_unlock_checklist(tenant_id=tenant_id)}


@router.get("/a1-intersection-status", response_model=ItemResponse)
async def get_a1_intersection_status(
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """A1 intersection read-only gate/Pareto — rank_claim never auto-true.

    Args:
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_a1_intersection_status

    return {"data": eval_a1_intersection_status()}


@router.get("/security-sec-p2a-status", response_model=ItemResponse)
async def get_security_sec_p2a_status(
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """SEC-P2a S1 pack + OOS/untested disclosure — accuracy_claim stays false.

    Args:
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_security_sec_p2a_status

    return {"data": eval_security_sec_p2a_status()}


@router.get("/preference-status", response_model=ItemResponse)
async def get_preference_status(
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Preference pack facilitation status — accuracy_claim stays false.

    Args:
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_preference_pack_status

    return {"data": eval_preference_pack_status(tenant_id=tenant_id)}


@router.get("/scorecard-status", response_model=ItemResponse)
async def get_scorecard_status(
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Scorecard honesty status — accuracy_claim / authorize stay false.

    Args:
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_scorecard_status

    return {"data": eval_scorecard_status(tenant_id=tenant_id)}


@router.get("/evidence-audit-status", response_model=ItemResponse)
async def get_evidence_audit_status(
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Evidence audit status — hash + attestation; accuracy_claim stays false.

    Args:
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_evidence_audit_status

    return {"data": eval_evidence_audit_status(tenant_id=tenant_id)}


@router.get("/worksheet-pack-status", response_model=ItemResponse)
async def get_worksheet_pack_status(
    tenant_id: str = "eval-v1",
    limit: int = Query(20, ge=1, le=100),
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """List human worksheet packs — accuracy_claim stays false.

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_worksheet_pack_status

    return {"data": eval_worksheet_pack_status(tenant_id=tenant_id, limit=limit)}


@router.post("/worksheet-pack-generate", response_model=ItemResponse)
async def post_worksheet_pack_generate(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Generate blank G2b/preference worksheets — never accuracy.

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_worksheet_pack_generate

    body = body or {}
    tid = str(body.get("tenant_id") or "eval-v1")
    try:
        out = eval_worksheet_pack_generate(
            tenant_id=tid,
            skip_g2b=bool(body.get("skip_g2b")),
            skip_preference=bool(body.get("skip_preference")),
        )
    except (ValueError, FileNotFoundError, RuntimeError, ImportError) as e:
        return {"data": {"ok": False, "error": str(e), "accuracy_claim": False}}
    # 为什么：默认路径 — worksheet pack generate 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        note_external_resume(
            tid,
            source="eval.store.worksheet_pack_generate",
            run_id=tid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.worksheet_pack_generate",
            exc_info=True,
        )
    return {"data": out}


@router.get("/worksheet-pack-file", response_model=ItemResponse)
async def get_worksheet_pack_file(
    stamp: str = Query(...),
    filename: str = Query(...),
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Download one pack file as JSON/text payload.

    Args:
        stamp: stamp 参数。
        filename: filename 参数。
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_worksheet_pack_file

    return {
        "data": eval_worksheet_pack_file(stamp, filename, tenant_id=tenant_id)
    }


@router.get("/g2c-status", response_model=ItemResponse)
async def get_g2c_status(
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """G2c self-consistency status (intra-rater; never accuracy).

    Args:
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_g2c_status

    return {"data": eval_g2c_status(tenant_id=tenant_id)}


@router.get("/g2c-retest-queue", response_model=ItemResponse)
async def get_g2c_retest_queue(
    tenant_id: str = "eval-v1",
    limit: int = Query(100, ge=1, le=500),
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """获取 G2C 复测队列。

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
        _auth: 鉴权依赖注入（未使用）。
    """
    from core.api.core_facade import eval_list_g2c_retest_queue

    return {"data": eval_list_g2c_retest_queue(tenant_id=tenant_id, limit=limit)}


@router.post("/g2c-retest", response_model=ItemResponse)
async def post_g2c_retest(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Record same-annotator retest — not a second annotator / not accuracy.

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_record_g2c_retest

    body = body or {}
    # 为什么：禁止客户端伪造 accuracy_claim，诚实锁保持 false，避免把复测当准确率宣称
    if body.get("accuracy_claim") is True:
        return {
            "data": {
                "ok": False,
                "error": "accuracy_claim_forbidden",
                "accuracy_claim": False,
            }
        }
    task_id = str(body.get("task_id") or "").strip()
    if not task_id:
        return {"data": {"ok": False, "error": "task_id required"}}
    if "pass" not in body and "passed" not in body:
        return {"data": {"ok": False, "error": "pass (bool) required"}}
    passed = body.get("pass") if "pass" in body else body.get("passed")
    try:
        out = eval_record_g2c_retest(
            task_id,
            passed=bool(passed),
            notes=str(body.get("notes") or ""),
            rationale=str(body.get("rationale") or ""),
            tenant_id=str(body.get("tenant_id") or "eval-v1"),
        )
    except ValueError as e:
        return {"data": {"ok": False, "error": str(e)}}
    # 为什么：默认路径 — eval g2c-retest 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(task_id)
        note_external_resume(
            sid,
            source="eval.store.g2c_retest",
            run_id=sid,
            extra={
                "passed": bool(passed),
                "tenant_id": str(body.get("tenant_id") or "eval-v1"),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.g2c_retest",
            exc_info=True,
        )
    return {"data": out}


@router.post("/g2c-report", response_model=ItemResponse)
async def post_g2c_report(
    body: Optional[Dict[str, Any]] = None,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """Compute intra-rater κ / agreement; accuracy_claim stays false.

    Args:
        body: 请求体 dict。
        _auth: _auth 参数。
    """
    from core.api.core_facade import eval_compute_g2c_report

    body = body or {}
    # 为什么：G2C 报告只做一致性指标，禁止请求体打开 accuracy_claim 诚实锁
    if body.get("accuracy_claim") is True:
        return {
            "data": {
                "ok": False,
                "error": "accuracy_claim_forbidden",
                "accuracy_claim": False,
            }
        }
    out = eval_compute_g2c_report(
        tenant_id=str(body.get("tenant_id") or "eval-v1"),
        persist=bool(body.get("persist", True)),
    )
    # 为什么：默认路径 — eval g2c-report 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(body.get("tenant_id") or "eval-v1")
        note_external_resume(
            sid,
            source="eval.store.g2c_report",
            run_id=sid,
            extra={"persist": bool(body.get("persist", True))},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.g2c_report",
            exc_info=True,
        )
    return {"data": out}


@router.get("/gates", response_model=ItemResponse)
async def list_gates(
    tenant_id: str = "eval-v1",
    limit: int = Query(50, ge=1, le=200),
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """列出评测门禁记录。

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
        _auth: 鉴权依赖注入（未使用）。
    """
    from core.api.core_facade import eval_list_gates

    items = eval_list_gates(tenant_id=tenant_id, limit=limit)
    return {"data": {"items": items, "total": len(items)}}


@router.get("/gates/{gate_id}", response_model=ItemResponse)
async def get_gate(
    gate_id: str,
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """按 ID 获取单条门禁记录。

    Args:
        gate_id: 门禁记录 ID。
        tenant_id: 租户 ID。
        _auth: 鉴权依赖注入（未使用）。
    """
    from core.api.core_facade import eval_get_gate

    row = eval_get_gate(gate_id, tenant_id=tenant_id)
    return {"data": row or {"error": "not_found", "id": gate_id}}


@router.get("/reports", response_model=ItemResponse)
async def list_store_reports(
    request: Request,
    tenant_id: str = "eval-v1",
    limit: int = Query(50, ge=1, le=200),
    _auth: str = Depends(require_auth),
) -> Union[Dict[str, Any], Response]:
    """UI-2 — list eval store reports (proxy when AIPLAT_EVAL_SERVICE_URL set).

    Args:
        request: request 参数。
        tenant_id: 租户 ID。
        limit: 返回条数上限。
        _auth: _auth 参数。
    """
    proxied = await proxy_eval_store(request, path="/store/reports")
    if proxied is not None:
        return proxied
    from core.api.core_facade import eval_list_reports

    items = eval_list_reports(tenant_id=tenant_id, limit=limit)
    return {"data": {"items": items, "total": len(items)}}


@router.post("/reports/compare", response_model=ItemResponse)
async def compare_store_reports(
    request: Request,
    body: Dict[str, Any],
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Union[Dict[str, Any], Response]:
    """P1b — baseline vs candidate; comparable only if same composite_version.

    Args:
        request: request 参数。
        body: 请求体 dict。
        tenant_id: 租户 ID。
        _auth: _auth 参数。
    """
    proxied = await proxy_eval_store(
        request, path="/store/reports/compare", method="POST"
    )
    if proxied is not None:
        return proxied
    from core.api.core_facade import eval_compare_reports

    bid = str((body or {}).get("baseline_id") or "").strip()
    cid = str((body or {}).get("candidate_id") or "").strip()
    if not bid or not cid:
        raise HTTPException(status_code=422, detail="baseline_id and candidate_id required")
    out = eval_compare_reports(bid, cid, tenant_id=tenant_id)
    # 为什么：默认路径 — eval reports.compare 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(bid)
        note_external_resume(
            sid,
            source="eval.store.reports_compare",
            run_id=sid,
            extra={"baseline_id": bid, "candidate_id": cid, "tenant_id": tenant_id},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.store.reports_compare",
            exc_info=True,
        )
    return {"data": out}


@router.get("/reports/{report_id}", response_model=ItemResponse)
async def get_store_report(
    request: Request,
    report_id: str,
    tenant_id: str = "eval-v1",
    _auth: str = Depends(require_auth),
) -> Union[Dict[str, Any], Response]:
    """按 ID 获取评测 store 报告（可代理上游）。

    Args:
        request: FastAPI 请求（上游代理用）。
        report_id: 报告 ID。
        tenant_id: 租户 ID。
        _auth: 鉴权依赖注入（未使用）。
    """
    proxied = await proxy_eval_store(request, path=f"/store/reports/{report_id}")
    if proxied is not None:
        return proxied
    from core.api.core_facade import eval_get_report

    row = eval_get_report(report_id, tenant_id=tenant_id)
    return {"data": row or {"error": "not_found", "id": report_id}}
