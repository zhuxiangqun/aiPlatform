"""Session 事件门面（Phase B）— 进度写入唯一入口（内部符号）。

非目标：不新建第三套进度 DB；不替代 execution_store 遥测全量。
读序：emit_session_event → PipelineRunStore.append_run_event；
get_events 按 session_id(=project_id) 解析 run 后切片；
resume_session 委托 PipelineEngine.resume_from_checkpoint（B0）。

进度判定：见 PROGRESS_WRITE_CHECKLIST / is_progress_event。
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional, Sequence

from pydantic import BaseModel, Field

_log = logging.getLogger("aiplat.session_events")

# ── B1：进度写入判定清单（B6/B-Hard 依此；与规划 §3.3 Phase B 表同步）──

# English tokens only in engine tree (arch_guard §78b). Chinese copy lives in
# docs/architecture/plans/harness-os-infra-managed-agents.md Phase B table.
PROGRESS_WRITE_CHECKLIST: Dict[str, Sequence[str]] = {
    "must_via_facade": (
        "stage start/complete/fail and _current_stage_idx advance",
        "HITL pause/resume decision points",
        "checkpoint snapshots used by resume_session",
        "run/phase state-machine transitions",
        "stage-complete bus events that drive recovery",
    ),
    "may_bypass_if_non_progress": (
        "pure telemetry/metrics counters",
        "ephemeral cache / non-business debug logs",
        "file caches unrelated to recovery",
        "non-authoritative display metadata",
        "explicit non_progress=true bus messages",
    ),
}

# pipeline_run_store 既有 progress 类 event_type（经门面写入）
PROGRESS_EVENT_TYPES = frozenset(
    {
        "pipeline_started",
        "pipeline_progress",
        "pipeline_hitl",
        "pipeline_finished",
        "pipeline_failed",
        "pipeline_cancelled",
        "pipeline_paused",
        "pipeline_forked",
        "stage_started",
        "stage_completed",
        "stage_failed",
        "session_checkpoint",
        # Phase E / Q7 session graph
        "session_child_spawned",
        "session_child_summary",
        "session_parent_linked",
    }
)

# B6 白名单：进度写入允许的模块限定名（守卫后续扫描用）
PROGRESS_EMIT_ALLOWLIST = frozenset(
    {
        "core.harness.execution.session_events.emit_session_event",
    }
)

# B-Hard：故障域三分（卡在 llm / tool / 策略）；与 FailoverReason 合并使用，不新建平行枚举文件
STALL_DOMAINS = frozenset({"llm", "tool", "policy"})

_FAILURE_TYPE_TO_STALL = {
    "rate_limit": "llm",
    "timeout": "llm",
    "context_overflow": "llm",
    "model_unavailable": "llm",
    "format_error": "llm",
    "policy_denied": "policy",
    "needs_clarification": "policy",
}


class SessionEvent(BaseModel):
    """Session 事件最小 schema（append-only 日志一行）。

    Args 见字段；seq 由后端分配。
    """

    session_id: str = ""
    run_id: str = ""
    seq: int = 0
    event_type: str = ""
    stage_id: str = ""
    timestamp: float = 0.0
    payload: Dict[str, Any] = Field(default_factory=dict)
    non_progress: bool = False

    class Config:
        """Pydantic 配置：允许额外字段，便于适配旧 payload。"""

        extra = "allow"


def is_progress_event(event_type: str, *, non_progress: bool = False) -> bool:
    """判断是否算「进度写入」（须经本门面）。

    Args:
        event_type: 事件类型字符串。
        non_progress: 调用方显式声明非进度。

    Returns:
        True 表示影响 resume / 阶段完成宣称，须经 emit_session_event。
    """
    if non_progress:
        return False
    return (event_type or "").strip() in PROGRESS_EVENT_TYPES


def stall_domain_for_error(error_message: str = "", *, exception_type: str = "") -> str:
    """将错误文案映射为 stall 域（llm / tool / policy）。

    显式 payload 优先走 classify_session_stall；本函数供 emit 前注入 stall_domain。
    复用 FailureClassifier，另识别 tool 类关键字；未知 → \"\"。

    Args:
        error_message: 错误消息。
        exception_type: 可选异常类型名。

    Returns:
        ``llm`` / ``tool`` / ``policy`` / 空串。
    """
    msg = f"{error_message or ''} {exception_type or ''}".strip()
    if not msg:
        return ""
    low = msg.lower()
    # tool before generic classifier — tool timeouts still count as tool stall
    if any(
        tok in low
        for tok in (
            "tool_call",
            "tool error",
            "tool_error",
            "sys_tool",
            "tooltimeout",
            "tool timeout",
        )
    ):
        return "tool"
    try:
        from core.harness.execution.failure_classifier import FailureClassifier

        ft = FailureClassifier.classify(error_message, exception_type)
    except Exception:
        ft = "unknown"
    mapped = _FAILURE_TYPE_TO_STALL.get(ft, "")
    if mapped:
        return mapped
    if "policy" in low or "denied" in low or "rbac" in low:
        return "policy"
    if "llm" in low or "model" in low or "openai" in low:
        return "llm"
    return ""


def classify_session_stall(
    session_id: str,
    *,
    run_id: str = "",
) -> Optional[str]:
    """从 session 事件尾部判定卡住域（B-Hard 故障注入可区分性）。

    优先读 payload.stall_domain / stuck_at；否则从 error 字段推断。
    自新到旧扫描进度事件，返回首个可判定域。

    Args:
        session_id: 会话 / project_id。
        run_id: 可选限定 run。

    Returns:
        ``llm`` / ``tool`` / ``policy``；无法判定则 None。
    """
    events = get_events(
        session_id,
        offset=0,
        limit=200,
        run_id=run_id,
        include_non_progress=True,
    )
    for ev in reversed(events):
        payload = ev.payload if isinstance(ev.payload, dict) else {}
        explicit = str(
            payload.get("stall_domain") or payload.get("stuck_at") or ""
        ).strip().lower()
        if explicit in STALL_DOMAINS:
            return explicit
        err = str(
            payload.get("error")
            or payload.get("error_message")
            or payload.get("message")
            or ""
        )
        domain = stall_domain_for_error(err)
        if domain in STALL_DOMAINS:
            return domain
        if ev.event_type == "pipeline_hitl" and "policy" in err.lower():
            return "policy"
    return None


def _resolve_run_id(session_id: str, run_id: str = "") -> str:
    """解析 run_id：显式优先，否则取 session(=project) 最新 run。

    Args:
        session_id: 会话 / project_id。
        run_id: 可选显式 run。

    Returns:
        非空 run_id；无法解析则 ""。
    """
    rid = (run_id or "").strip()
    if rid:
        return rid
    sid = (session_id or "").strip()
    if not sid:
        return ""
    try:
        from core.harness.execution.pipeline_run_store import get_pipeline_run_store

        run = get_pipeline_run_store().get_run_by_project(sid)
        if run:
            return str(run.get("run_id") or "")
    except Exception:
        _log.debug("resolve run_id failed session=%s", sid, exc_info=True)
    return ""


def emit_session_event(
    *,
    session_id: str,
    event_type: str,
    run_id: str = "",
    stage_id: str = "",
    payload: Optional[Dict[str, Any]] = None,
    non_progress: bool = False,
) -> int:
    """追加一条 Session 事件（进度写入唯一入口）。

    适配后端：PipelineRunStore.append_run_event（不新建表）。
    进度类事件禁止绕过本函数直写 store（B-Hard / B6）。

    Args:
        session_id: 会话 / project_id。
        event_type: 事件类型（见 PROGRESS_EVENT_TYPES）。
        run_id: pipeline run；空则按 session 解析最新 run。
        stage_id: 可选阶段标识。
        payload: 载荷；会注入 session_id / non_progress 标记。
        non_progress: True 时不参与续跑判定（仍可落日志）。

    Returns:
        后端 seq（若可读）；不可读时返回 0。

    Raises:
        ValueError: 无法解析 run_id。
    """
    sid = (session_id or "").strip()
    et = (event_type or "").strip()
    if not et:
        raise ValueError("event_type is required")
    rid = _resolve_run_id(sid, run_id)
    if not rid:
        raise ValueError(
            f"run_id required or resolvable from session_id={sid!r}"
        )

    body: Dict[str, Any] = dict(payload or {})
    body.setdefault("session_id", sid)
    if non_progress or not is_progress_event(et, non_progress=non_progress):
        body["non_progress"] = True
    else:
        body.setdefault("non_progress", False)
    body.setdefault("emitted_via", "session_events")

    from core.harness.execution.pipeline_run_store import get_pipeline_run_store

    store = get_pipeline_run_store()
    store.append_run_event(rid, et, stage_id=stage_id or "", payload=body)

    # 尽量回读最后 seq（同 run 尾部）
    try:
        evs = store.list_run_events(rid, limit=1)
        # list 按 seq ASC；limit 1 是最早一条。取尾部需大 limit。
        evs = store.list_run_events(rid, limit=500)
        if evs:
            return int(evs[-1].get("seq") or 0)
    except Exception:
        _log.debug("read back seq failed run=%s", rid, exc_info=True)
    return 0


def get_events(
    session_id: str,
    offset: int = 0,
    limit: int = 100,
    *,
    run_id: str = "",
    include_non_progress: bool = True,
) -> List[SessionEvent]:
    """按 session 切片读取事件（压缩不得删 log，只影响调用方过滤）。

    Args:
        session_id: 会话 / project_id。
        offset: 跳过前 N 条（按 seq 升序）。
        limit: 最多返回条数。
        run_id: 可选限定 run；空则最新 run。
        include_non_progress: False 时过滤 payload.non_progress。

    Returns:
        SessionEvent 列表（可能为空）。
    """
    sid = (session_id or "").strip()
    rid = _resolve_run_id(sid, run_id)
    if not rid:
        return []

    from core.harness.execution.pipeline_run_store import get_pipeline_run_store

    raw = get_pipeline_run_store().list_run_events(rid, limit=max(500, offset + limit))
    out: List[SessionEvent] = []
    for row in raw:
        payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}
        np = bool(payload.get("non_progress"))
        if not include_non_progress and np:
            continue
        out.append(
            SessionEvent(
                session_id=str(payload.get("session_id") or sid),
                run_id=str(row.get("run_id") or rid),
                seq=int(row.get("seq") or 0),
                event_type=str(row.get("event_type") or ""),
                stage_id=str(row.get("stage_id") or ""),
                timestamp=float(row.get("created_at") or 0.0),
                payload=payload,
                non_progress=np,
            )
        )
    if offset:
        out = out[offset:]
    if limit >= 0:
        out = out[:limit]
    return out


async def resume_session(
    session_id: str,
    *,
    run_id: str = "",
    config: Any = None,
    worker_id: str = "",
    acquire_writer: bool = True,
) -> Dict[str, Any]:
    """按 session_id 续跑（规划名；实现委托 resume_from_checkpoint）。

    Args:
        session_id: 会话 / project_id。
        run_id: 可选；空则取该 session 最新 run。
        config: 可选 PipelineConfig / dict；空则从 run 记录读取。
        worker_id: E2 writer 租约身份；空则自动生成。
        acquire_writer: False 跳过租约（只读探测）；默认 True 防双活写。

    Returns:
        续跑后的 pipeline state dict。

    Raises:
        ValueError: 找不到 run 或状态。
        SessionWriterConflict: 另一 worker 仍持有写租约。
    """
    sid = (session_id or "").strip()
    rid = _resolve_run_id(sid, run_id)
    if not rid:
        raise ValueError(f"no pipeline run for session_id={sid!r}")

    from core.harness.execution.pipeline_run_store import get_pipeline_run_store
    from core.api.core_facade import create_pipeline_engine

    lease: Optional[Dict[str, Any]] = None
    if acquire_writer:
        from core.harness.execution.session_lease import (
            acquire_session_writer,
            release_session_writer,
            renew_session_writer,
            session_writer_holder,
        )

        # Surface holder for diagnostics before steal/conflict
        _ = session_writer_holder(sid)
        lease = acquire_session_writer(sid, worker_id=worker_id)
        renew_session_writer(sid, worker_id=str(lease.get("worker_id") or ""))

    try:
        store = get_pipeline_run_store()
        run = store.get_run(rid)
        if not run:
            raise ValueError(f"run not found: {rid}")

        cfg = config
        if cfg is None:
            cfg = run.get("config") or {}
            if isinstance(cfg, str):
                import json as _json

                try:
                    cfg = _json.loads(cfg) if cfg else {}
                except Exception:
                    cfg = {}

        engine = create_pipeline_engine(config=cfg)
        state = await engine.resume_from_checkpoint(rid, sid)
        out = dict(state) if state is not None else {}
        # 为什么：Q7 金路径要求 resume 后父侧可见子摘要/事件边（非仅 get_events）
        view = child_session_resume_view(sid)
        out["_session_edges"] = view.get("edges") or []
        out["_child_summaries"] = view.get("child_summaries") or []
        out["_brain_hosts"] = list(view.get("brain_hosts") or [])
        out["_q7_gold_path_satisfied"] = bool(view.get("q7_gold_path_satisfied"))
        return out
    finally:
        if lease:
            from core.harness.execution.session_lease import release_session_writer

            release_session_writer(
                sid,
                worker_id=str(lease.get("worker_id") or ""),
            )


def note_external_resume(
    session_id: str,
    *,
    source: str,
    run_id: str = "",
    extra: Optional[Dict[str, Any]] = None,
) -> bool:
    """非 Pipeline 续跑入口的 best-effort Session 登记（默认路径收敛）。

    Agent / Graph HTTP resume 等无 ``resume_session`` 可走时，仍应留下事件面痕迹。
    无对应 pipeline run 时静默返回 False（不抛）。

    Args:
        session_id: 会话 id（或可映射到 project_id 的标识）。
        source: 调用来源标签（如 ``agents.http`` / ``graphs.http``）。
        run_id: 可选 pipeline run；空则尝试从 session 解析。
        extra: 附加载荷字段。

    Returns:
        是否成功写入事件。
    """
    sid = (session_id or "").strip()
    if not sid:
        return False
    try:
        rid = _resolve_run_id(sid, run_id)
        if not rid:
            return False
        body: Dict[str, Any] = {"source": str(source or "unknown")}
        if extra:
            body.update(dict(extra))
        emit_session_event(
            session_id=sid,
            event_type="external_resume",
            run_id=rid,
            payload=body,
            non_progress=True,
        )
        return True
    except Exception:
        _log.debug(
            "note_external_resume skipped session=%s source=%s",
            sid,
            source,
            exc_info=True,
        )
        return False


def child_session_resume_view(session_id: str) -> Dict[str, Any]:
    """父 session 续跑可见的子边/摘要视图（Q7 resume-surface）。

    Args:
        session_id: 父 session id。

    Returns:
        ``edges`` / ``child_summaries`` / ``brain_hosts`` / ``q7_gold_path_satisfied``。
    """
    sid = (session_id or "").strip()
    edges = list_session_edges(sid) if sid else []
    summaries = [e for e in edges if e.get("kind") == "summary"]
    return {
        "session_id": sid,
        "edges": edges,
        "child_summaries": summaries,
        "brain_hosts": list_brain_hosts(sid) if sid else [],
        "q7_gold_path_satisfied": q7_gold_path_satisfied(sid) if sid else False,
    }


def _ensure_session_run(session_id: str) -> str:
    """Ensure a pipeline run exists for session_id; return run_id.

    Args:
        session_id: session / project_id.
    """
    import uuid

    sid = (session_id or "").strip()
    if not sid:
        raise ValueError("session_id is required")
    from core.harness.execution.pipeline_run_store import get_pipeline_run_store

    store = get_pipeline_run_store()
    existing = store.get_run_by_project(sid)
    if existing and existing.get("run_id"):
        return str(existing["run_id"])
    rid = f"run-{uuid.uuid4().hex[:12]}"
    store.create_run(rid, sid, total_stages=0)
    return rid


def _brain_host_id() -> str:
    """当前 brain 的 ``AIPLAT_HOST_ID``（空则 ``local``）。"""
    import os

    return (os.getenv("AIPLAT_HOST_ID") or "").strip() or "local"


def spawn_child_session(
    parent_session_id: str,
    *,
    shared_session: bool = False,
    label: str = "",
    host_id: str = "",
) -> Dict[str, Any]:
    """Spawn a child session edge for FanOut/Subagent (Phase E / Q7).

    Default ``shared_session=False`` creates an **independent** child session
    (Q7 gold path). ``shared_session=True`` reuses the parent id and **must not**
    be treated as Q7 satisfaction (A0-7).

    Args:
        parent_session_id: parent session / project_id.
        shared_session: when True, child_session_id == parent (explicit share).
        label: optional label stored on the edge payload.
        host_id: brain host stamp；空则读 ``AIPLAT_HOST_ID``。

    Returns:
        Dict with parent_session_id, child_session_id, child_run_id,
        shared_session, parent_run_id, host_id.
    """
    import uuid

    parent = (parent_session_id or "").strip()
    if not parent:
        raise ValueError("parent_session_id is required")
    parent_run_id = _ensure_session_run(parent)
    hid = (host_id or "").strip() or _brain_host_id()

    if shared_session:
        emit_session_event(
            session_id=parent,
            run_id=parent_run_id,
            event_type="session_child_spawned",
            payload={
                "child_session_id": parent,
                "shared_session": True,
                "label": label or "",
                "q7_eligible": False,
                "host_id": hid,
            },
        )
        return {
            "parent_session_id": parent,
            "parent_run_id": parent_run_id,
            "child_session_id": parent,
            "child_run_id": parent_run_id,
            "shared_session": True,
            "q7_eligible": False,
            "host_id": hid,
        }

    child_sid = f"{parent}__child__{uuid.uuid4().hex[:10]}"
    child_rid = f"run-{uuid.uuid4().hex[:12]}"
    from core.harness.execution.pipeline_run_store import get_pipeline_run_store

    get_pipeline_run_store().create_run(child_rid, child_sid, total_stages=0)

    emit_session_event(
        session_id=parent,
        run_id=parent_run_id,
        event_type="session_child_spawned",
        payload={
            "child_session_id": child_sid,
            "child_run_id": child_rid,
            "shared_session": False,
            "label": label or "",
            "q7_eligible": True,
            "host_id": hid,
        },
    )
    emit_session_event(
        session_id=child_sid,
        run_id=child_rid,
        event_type="session_parent_linked",
        payload={
            "parent_session_id": parent,
            "parent_run_id": parent_run_id,
            "shared_session": False,
            "host_id": hid,
        },
    )
    return {
        "parent_session_id": parent,
        "parent_run_id": parent_run_id,
        "child_session_id": child_sid,
        "child_run_id": child_rid,
        "shared_session": False,
        "q7_eligible": True,
        "host_id": hid,
    }

def record_child_summary(
    parent_session_id: str,
    child_session_id: str,
    summary: str,
    *,
    run_id: str = "",
    host_id: str = "",
) -> int:
    """Record child result summary onto the parent session event log.

    Args:
        parent_session_id: parent session.
        child_session_id: child session (must differ when Q7).
        summary: short summary text for parent resume visibility.
        run_id: optional parent run_id.
        host_id: brain host stamp；空则读 ``AIPLAT_HOST_ID``。

    Returns:
        Event seq from emit_session_event.
    """
    parent = (parent_session_id or "").strip()
    child = (child_session_id or "").strip()
    if not parent or not child:
        raise ValueError("parent_session_id and child_session_id are required")
    rid = run_id or _ensure_session_run(parent)
    hid = (host_id or "").strip() or _brain_host_id()
    return emit_session_event(
        session_id=parent,
        run_id=rid,
        event_type="session_child_summary",
        payload={
            "child_session_id": child,
            "summary": (summary or "")[:4000],
            "shared_session": child == parent,
            "host_id": hid,
        },
    )


def list_session_edges(session_id: str) -> List[Dict[str, Any]]:
    """List parent→child edges and summaries for a session.

    Args:
        session_id: parent (or any) session_id to scan.

    Returns:
        List of edge dicts (spawn / summary kinds).
    """
    edges: List[Dict[str, Any]] = []
    for ev in get_events(session_id, offset=0, limit=500):
        if ev.event_type == "session_child_spawned":
            edges.append(
                {
                    "kind": "spawn",
                    "parent_session_id": session_id,
                    "child_session_id": str(ev.payload.get("child_session_id") or ""),
                    "shared_session": bool(ev.payload.get("shared_session")),
                    "q7_eligible": bool(ev.payload.get("q7_eligible")),
                    "label": str(ev.payload.get("label") or ""),
                    "host_id": str(ev.payload.get("host_id") or ""),
                    "seq": ev.seq,
                }
            )
        elif ev.event_type == "session_child_summary":
            edges.append(
                {
                    "kind": "summary",
                    "parent_session_id": session_id,
                    "child_session_id": str(ev.payload.get("child_session_id") or ""),
                    "summary": str(ev.payload.get("summary") or ""),
                    "shared_session": bool(ev.payload.get("shared_session")),
                    "host_id": str(ev.payload.get("host_id") or ""),
                    "seq": ev.seq,
                }
            )
    return edges


def list_brain_hosts(parent_session_id: str) -> List[str]:
    """独立子 spawn 边上的 distinct brain ``host_id``（many-brains 可观测面）。

    Args:
        parent_session_id: 父 session id。

    Returns:
        排序后的 host_id 列表（空串忽略）。
    """
    hosts: set[str] = set()
    for e in list_session_edges(parent_session_id):
        if e.get("kind") != "spawn" or e.get("shared_session"):
            continue
        hid = str(e.get("host_id") or "").strip()
        if hid:
            hosts.add(hid)
    return sorted(hosts)


def q7_gold_path_satisfied(parent_session_id: str) -> bool:
    """Whether parent has an independent child spawn + summary (Q7 hard path).

    Shared-session edges never satisfy this check.

    Args:
        parent_session_id: parent session to evaluate.
    """
    edges = list_session_edges(parent_session_id)
    independent = [
        e
        for e in edges
        if e.get("kind") == "spawn"
        and not e.get("shared_session")
        and e.get("child_session_id")
        and e.get("child_session_id") != parent_session_id
    ]
    if not independent:
        return False
    child_ids = {e["child_session_id"] for e in independent}
    summaries = [
        e
        for e in edges
        if e.get("kind") == "summary"
        and e.get("child_session_id") in child_ids
        and not e.get("shared_session")
    ]
    return bool(summaries)


def assert_q7_gold_path(parent_session_id: str) -> Dict[str, Any]:
    """Q7 硬门：独立子金路径未满足则抛错（共享路径永不通过）。

    Args:
        parent_session_id: 父 session id。

    Returns:
        ``child_session_resume_view`` 快照（含 ``q7_gold_path_satisfied=True``）。

    Raises:
        ValueError: 金路径未满足（含仅有 shared_session 边）。
    """
    sid = (parent_session_id or "").strip()
    view = child_session_resume_view(sid)
    if not view.get("q7_gold_path_satisfied"):
        raise ValueError(
            f"q7_gold_path_not_satisfied session={sid!r} "
            f"(shared_session edges never count; need independent spawn+summary)"
        )
    return view

