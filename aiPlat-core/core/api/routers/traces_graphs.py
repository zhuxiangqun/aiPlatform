"""traces_graphs：评测服务模块。

职责：见同目录 README / 调用方。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Annotated, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from core.api.deps import actor_from_http
from core.api.utils.run_contract import wrap_execution_result_as_run_summary
from core.api.core_facade import KernelRuntime, get_harness  # P0-A2: 经 CoreFacade
from core.api.core_facade import get_kernel_runtime  # P0-A2: 经 CoreFacade
from core.api.core_facade import ExecutionRequest  # P0-A2: 经 CoreFacade
from core.api.core_facade import get_policy_gate, PolicyDecision  # P0-A2: 经 CoreFacade
from core.services.trace_service import SpanStatus
import logging

router = APIRouter()

RuntimeDep = Annotated[Optional[KernelRuntime], Depends(get_kernel_runtime)]


def _store(rt: Optional[KernelRuntime]):
    return getattr(rt, "execution_store", None) if rt else None


def _trace_service(rt: Optional[KernelRuntime]):
    return getattr(rt, "trace_service", None) if rt else None


def _inject_http_request_context(payload: Any, http_request: Request, *, entrypoint: str) -> Any:
    """
    Best-effort: inject tenant/actor/request identity from headers into payload.context.
    Used for tenant/actor propagation into harness/syscalls.
    """
    if not isinstance(payload, dict):
        return payload
    try:
        ctx = payload.get("context") if isinstance(payload.get("context"), dict) else {}
        ctx = dict(ctx) if isinstance(ctx, dict) else {}
        ctx.setdefault("entrypoint", str(entrypoint or "api"))

        # Spoofable identity only via actor_from_http (DEV_MODE / identity secret).
        actor = actor_from_http(http_request, payload)
        tenant_id = actor.get("tenant_id")
        actor_id = actor.get("actor_id")
        actor_role = actor.get("actor_role")
        req_id = http_request.headers.get("X-AIPLAT-REQUEST-ID") or http_request.headers.get("x-aiplat-request-id")
        if tenant_id:
            ctx.setdefault("tenant_id", str(tenant_id))
        if actor_id:
            ctx.setdefault("actor_id", str(actor_id))
        if actor_role:
            ctx.setdefault("actor_role", str(actor_role))
        if req_id:
            ctx.setdefault("request_id", str(req_id))
        payload["context"] = ctx
    except Exception:
        return payload
    return payload


# ==================== Trace / Graph Persistence ====================


@router.get("/traces", response_model=Dict[str, Any])
async def list_traces(limit: int = 100, offset: int = 0, status: Optional[str] = None, project_id: str = None, rt: RuntimeDep = None):
    """List persisted traces. Optional project_id filter: WHERE run_id LIKE 'prj_{id}%'.

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
        status: 状态。
        project_id: project 标识。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    items, total = await store.list_traces(limit=limit, offset=offset, status=status)
    # Post-query project filter
    if project_id and project_id.strip():
        prefix = f"prj_{project_id.strip()}"
        items = [t for t in items if (t.get("run_id") or "").startswith(prefix)]
        total = len(items)
    traces = [
        {
            **t,
            "start_time": datetime.utcfromtimestamp(t["start_time"]).isoformat() if t.get("start_time") else None,
            "end_time": datetime.utcfromtimestamp(t["end_time"]).isoformat() if t.get("end_time") else None,
        }
        for t in items
    ]
    return {"traces": traces, "total": total, "limit": limit, "offset": offset}


@router.get("/traces/{trace_id}", response_model=Dict[str, Any])
async def get_trace(trace_id: str, rt: RuntimeDep = None):
    """Get a persisted trace with spans.

    Args:
        trace_id: trace 标识。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    trace = await store.get_trace(trace_id, include_spans=True)
    if not trace:
        raise HTTPException(status_code=404, detail=f"Trace {trace_id} not found")
    trace["start_time"] = datetime.utcfromtimestamp(trace["start_time"]).isoformat() if trace.get("start_time") else None
    trace["end_time"] = datetime.utcfromtimestamp(trace["end_time"]).isoformat() if trace.get("end_time") else None
    for s in trace.get("spans", []) or []:
        s["start_time"] = datetime.utcfromtimestamp(s["start_time"]).isoformat() if s.get("start_time") else None
        s["end_time"] = datetime.utcfromtimestamp(s["end_time"]).isoformat() if s.get("end_time") else None
    return trace


@router.get("/traces/{trace_id}/executions", response_model=Dict[str, Any])
async def list_executions_by_trace(trace_id: str, limit: int = 100, offset: int = 0, rt: RuntimeDep = None):
    """List agent/skill executions linked to a trace_id.

    Args:
        trace_id: trace 标识。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    items = await store.list_executions_by_trace_id(trace_id, limit=limit, offset=offset)
    return {"trace_id": trace_id, "items": items, "limit": limit, "offset": offset}


@router.get("/graphs/runs/{run_id}", response_model=Dict[str, Any])
async def get_graph_run(run_id: str, rt: RuntimeDep = None):
    """Get a persisted LangGraph run (requires ExecutionStore).

    Args:
        run_id: 运行 ID。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    run = await store.get_graph_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Graph run {run_id} not found")
    run["start_time"] = datetime.utcfromtimestamp(run["start_time"]).isoformat() if run.get("start_time") else None
    run["end_time"] = datetime.utcfromtimestamp(run["end_time"]).isoformat() if run.get("end_time") else None
    return run


@router.get("/graphs/runs", response_model=Dict[str, Any])
async def list_graph_runs(
    limit: int = 100,
    offset: int = 0,
    graph_name: Optional[str] = None,
    status: Optional[str] = None,
    trace_id: Optional[str] = None,
    project_id: str = None,
    rt: RuntimeDep = None,
):
    """List persisted graph runs. Optional project_id filter.

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
        graph_name: graph_name 参数。
        status: 状态。
        trace_id: trace 标识。
        project_id: project 标识。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    result = await store.list_graph_runs(limit=limit, offset=offset, graph_name=graph_name, status=status, trace_id=trace_id)
    items = result.get("items", [])
    # Post-query project filter
    if project_id and project_id.strip():
        prefix = f"prj_{project_id.strip()}"
        items = [r for r in items if (r.get("run_id") or "").startswith(prefix)]
        result = {"items": items, "total": len(items)}
    items = result.get("items", [])
    for r in items:
        r["start_time"] = datetime.utcfromtimestamp(r["start_time"]).isoformat() if r.get("start_time") else None
        r["end_time"] = datetime.utcfromtimestamp(r["end_time"]).isoformat() if r.get("end_time") else None
    return {"runs": items, "total": result.get("total", 0), "limit": limit, "offset": offset}


@router.get("/graphs/runs/{run_id}/checkpoints", response_model=Dict[str, Any])
async def list_graph_checkpoints(run_id: str, limit: int = 100, offset: int = 0, rt: RuntimeDep = None):
    """List persisted checkpoints for a run.

    Args:
        run_id: 运行 ID。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    checkpoints = await store.list_graph_checkpoints(run_id, limit=limit, offset=offset)
    for c in checkpoints:
        c["created_at"] = datetime.utcfromtimestamp(c["created_at"]).isoformat() if c.get("created_at") else None
    return {"run_id": run_id, "checkpoints": checkpoints, "limit": limit, "offset": offset}


@router.get("/graphs/runs/{run_id}/checkpoints/{checkpoint_id}", response_model=Dict[str, Any])
async def get_graph_checkpoint(run_id: str, checkpoint_id: str, rt: RuntimeDep = None):
    """Get a persisted checkpoint by id.

    Args:
        run_id: 运行 ID。
        checkpoint_id: checkpoint 标识。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")
    ckpt = await store.get_graph_checkpoint(checkpoint_id)
    if not ckpt or ckpt.get("run_id") != run_id:
        raise HTTPException(status_code=404, detail=f"Checkpoint {checkpoint_id} not found")
    ckpt["created_at"] = datetime.utcfromtimestamp(ckpt["created_at"]).isoformat() if ckpt.get("created_at") else None
    return ckpt


@router.post("/graphs/runs/{run_id}/resume", response_model=Dict[str, Any])
async def resume_graph_run(run_id: str, request: dict, rt: RuntimeDep = None):
    """Create a new run from a checkpoint state (restore/resume semantics).

    Args:
        run_id: 运行 ID。
        request: request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")

    user_id = request.get("user_id", "system")
    if user_id != "system":
        # 为什么：NORM-POLICY-001 — graph HTTP ACL 只经 PolicyGate，禁止直调 perm_mgr
        parent = await store.get_graph_run(run_id)
        graph_name = parent.get("graph_name") if parent else None
        resource_id = f"graph:{graph_name}" if graph_name else f"graph_run:{run_id}"
        pr = await get_policy_gate().check_execute(user_id=str(user_id), resource_id=resource_id)
        if pr.decision == PolicyDecision.DENY:
            raise HTTPException(
                status_code=403,
                detail=pr.reason
                or f"User '{user_id}' lacks EXECUTE permission for '{resource_id}'",
            )

    checkpoint_id = request.get("checkpoint_id")
    step = request.get("step")

    ckpt = None
    if checkpoint_id:
        ckpt = await store.get_graph_checkpoint(checkpoint_id)
    elif step is not None:
        ckpt = await store.get_graph_checkpoint_by_step(run_id, int(step))
    else:
        ckpt = await store.get_latest_graph_checkpoint(run_id)

    if not ckpt:
        raise HTTPException(status_code=404, detail="Checkpoint not found")
    if ckpt.get("run_id") != run_id:
        raise HTTPException(status_code=400, detail="Checkpoint does not belong to run_id")

    resumed = await store.resume_graph_run(parent_run_id=run_id, checkpoint_id=ckpt["checkpoint_id"])
    if not resumed:
        raise HTTPException(status_code=500, detail="Failed to resume graph run")
    # 为什么：默认路径收敛 — Graph HTTP resume 登记 Session 事件（有 pipeline run 才写入）
    try:
        from core.harness.execution.session_events import note_external_resume

        _sid = str(
            request.get("session_id")
            or (resumed.get("session_id") if isinstance(resumed, dict) else "")
            or run_id
        )
        note_external_resume(
            _sid,
            source="graphs.http",
            extra={
                "parent_run_id": str(run_id),
                "checkpoint_id": str(ckpt.get("checkpoint_id") or ""),
                "new_run_id": str((resumed or {}).get("run_id") or ""),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on graph resume", exc_info=True
        )
    return resumed


@router.post("/graphs/compiled/react/execute", response_model=Dict[str, Any])
async def execute_compiled_react_graph(request: dict, http_request: Request):
    """Execute internal CompiledGraph-based ReAct workflow (checkpoint/callback enabled).

    Args:
        request: request 参数。
        http_request: http_request 参数。
    """
    payload = _inject_http_request_context(dict(request or {}), http_request, entrypoint="api")
    ctx0 = payload.get("context") if isinstance(payload.get("context"), dict) else {}
    user_id = payload.get("user_id") or (ctx0.get("actor_id") if isinstance(ctx0, dict) else None) or "system"
    from core.harness.utils.execute_session import mint_execute_session_id
    session_id = mint_execute_session_id(
        kind="graph",
        target_id="compiled_react",
        session_id=payload.get("session_id") or (ctx0.get("session_id") if isinstance(ctx0, dict) else None),
    )
    exec_req = ExecutionRequest(kind="graph", target_id="compiled_react", payload=payload, user_id=str(user_id), session_id=str(session_id))
    result = await get_harness().execute(exec_req)
    resp = wrap_execution_result_as_run_summary(result)
    # 为什么：默认路径 — compiled react graph execute 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(session_id)
        note_external_resume(
            sid,
            source="graphs.compiled_react.execute",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on graphs.compiled_react.execute",
            exc_info=True,
        )
    return JSONResponse(status_code=200 if resp.get("ok") else int(getattr(result, "http_status", 500) or 500), content=resp)


@router.post("/graphs/runs/{run_id}/resume/execute", response_model=Dict[str, Any])
async def resume_and_execute_compiled_graph(run_id: str, request: dict, rt: RuntimeDep = None):
    """Resume from a checkpoint and continue executing using CompiledGraph-based ReAct workflow.

    Args:
        run_id: 运行 ID。
        request: request 参数。
        rt: rt 参数。
    """
    store = _store(rt)
    if not store:
        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")

    user_id = request.get("user_id", "system")
    if user_id != "system":
        # 为什么：NORM-POLICY-001 — graph HTTP ACL 只经 PolicyGate，禁止直调 perm_mgr
        parent = await store.get_graph_run(run_id)
        graph_name = parent.get("graph_name") if parent else None
        resource_id = f"graph:{graph_name}" if graph_name else f"graph_run:{run_id}"
        pr = await get_policy_gate().check_execute(user_id=str(user_id), resource_id=resource_id)
        if pr.decision == PolicyDecision.DENY:
            raise HTTPException(
                status_code=403,
                detail=pr.reason
                or f"User '{user_id}' lacks EXECUTE permission for '{resource_id}'",
            )

    checkpoint_id = request.get("checkpoint_id")
    step = request.get("step")
    max_steps = int(request.get("max_steps", 10) or 10)
    checkpoint_interval = int(request.get("checkpoint_interval", 1) or 1)

    ckpt = None
    if checkpoint_id:
        ckpt = await store.get_graph_checkpoint(checkpoint_id)
    elif step is not None:
        ckpt = await store.get_graph_checkpoint_by_step(run_id, int(step))
    else:
        ckpt = await store.get_latest_graph_checkpoint(run_id)

    if not ckpt:
        raise HTTPException(status_code=404, detail="Checkpoint not found")
    if ckpt.get("run_id") != run_id:
        raise HTTPException(status_code=400, detail="Checkpoint does not belong to run_id")

    resumed = await store.resume_graph_run(parent_run_id=run_id, checkpoint_id=ckpt["checkpoint_id"])
    if not resumed:
        raise HTTPException(status_code=500, detail="Failed to resume graph run")
    try:
        from core.harness.execution.session_events import note_external_resume

        _sid = str(
            request.get("session_id")
            or (resumed.get("session_id") if isinstance(resumed, dict) else "")
            or run_id
        )
        note_external_resume(
            _sid,
            source="graphs.http.execute",
            extra={
                "parent_run_id": str(run_id),
                "checkpoint_id": str(ckpt.get("checkpoint_id") or ""),
                "new_run_id": str((resumed or {}).get("run_id") or ""),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on graph resume/execute", exc_info=True
        )

    restored_state = resumed.get("state") if isinstance(resumed.get("state"), dict) else {}
    restored_state["max_steps"] = max_steps

    class _DefaultModel:
        async def generate(self, prompt):
            return type("R", (), {"content": "DONE"})

    # Known exception to §5.7: compiled_graphs is a compilation artifact (not engine orchestration).
    # The router needs direct access to create_compiled_react_graph for trace/replay only.
    # This does not bypass pipeline orchestration (which stays in builder_project_service).
    from core.harness.execution.langgraph.compiled_graphs import create_compiled_react_graph
    from core.harness.execution.langgraph.core import GraphConfig

    # attach trace_id for correlation: run_id -> trace_id, and tool spans -> trace_id
    trace_id = None
    ts = _trace_service(rt)
    if ts:
        try:
            t = await ts.start_trace(
                name=f"graph:{resumed.get('graph_name') or 'compiled_react'}",
                attributes={
                    "graph_name": resumed.get("graph_name") or "compiled_react",
                    "graph_run_id": resumed.get("run_id"),
                    "parent_run_id": run_id,
                    "source": "graph",
                },
            )
            trace_id = t.trace_id
        except Exception:
            trace_id = None
    try:
        meta = restored_state.get("metadata") if isinstance(restored_state.get("metadata"), dict) else {}
        meta["trace_id"] = trace_id
        restored_state["metadata"] = meta
    except Exception as e:
        logging.warning(str(e), exc_info=True)

    graph = create_compiled_react_graph(model=_DefaultModel(), tools=[], max_steps=max_steps, graph_name=resumed.get("graph_name") or "compiled_react")
    try:
        final_state = await graph.execute(
            restored_state,
            config=GraphConfig(max_steps=max_steps, enable_checkpoints=True, checkpoint_interval=checkpoint_interval, enable_callbacks=True),
        )
    finally:
        if ts and trace_id:
            try:
                await ts.end_trace(trace_id, status=SpanStatus.SUCCESS)
            except Exception as e:
                logging.warning(str(e), exc_info=True)
            try:
                ts._context = None
            except Exception as e:
                logging.warning(str(e), exc_info=True)
    return {"parent_run_id": run_id, "run_id": resumed.get("run_id"), "checkpoint_id": resumed.get("checkpoint_id"), "final_state": final_state}



@router.post("/graphs/runs/{run_id}/stages/{stage_id}/step-run", response_model=Dict[str, Any])
async def step_run_stage(run_id: str, stage_id: str, request: dict, http_request: Request):
    """Step-Run: execute a single pipeline stage with mock input for debugging.

    Args:
        run_id: 运行 ID。
        stage_id: stage 标识。
        request: request 参数。
        http_request: http_request 参数。
    """
    rt = get_kernel_runtime()
    store = rt.execution_store if rt else None
    if not store:
        raise HTTPException(status_code=503, detail="Store not available")

    import time, json
    mock_input = (request or {}).get("mock_input", {}) if isinstance(request, dict) else {}

    # Check run exists
    run_data = await store.get_graph_run(run_id)
    if not run_data:
        raise HTTPException(status_code=404, detail="Run not found")

    try:
        from core.api.core_facade import create_pipeline_engine

        # Load the graph run state
        state = run_data.get("initial_state_json") or {}
        if isinstance(state, str):
            state = json.loads(state)

        # Create engine via facade and exec isolated stage
        engine = create_pipeline_engine(
            config=getattr(rt, "pipeline_config", None),
            execution_store=store,
        )
        start = time.time()
        result = await engine._exec_isolated_stage(
            stage_id=stage_id,
            mock_input=mock_input,
            state_ctx=state,
        )
        elapsed = (time.time() - start) * 1000

        # 为什么：默认路径 — graph stage step-run 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(run_id)
            note_external_resume(
                sid,
                source="graphs.stage.step_run",
                run_id=sid,
                extra={"stage_id": str(stage_id)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on graphs.stage.step_run",
                exc_info=True,
            )
        return {
            "stage_id": stage_id,
            "output": result,
            "elapsed_ms": round(elapsed, 1),
            "status": "completed",
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"stage_id": stage_id, "error": str(e), "status": "failed"},
        )
