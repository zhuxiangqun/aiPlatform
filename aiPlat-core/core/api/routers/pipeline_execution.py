"""
Core pipeline execution endpoints.

POST  /api/core/pipeline/run          → 202 Accepted + run_id
GET   /api/core/pipeline/{project_id}/state  → aggregated state
POST  /api/core/pipeline/{project_id}/cancel → cancel a running pipeline
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException, Request

from core.api.core_facade import get_pipeline_run_store  # P0-A2: 经 CoreFacade

router = APIRouter(prefix="/pipeline", tags=["pipeline"])

_log = logging.getLogger("aiplat.pipeline.api")

# ── v3.1: per-project lock — value is the owning run_id（旧任务 finally 不得清新 run）──
_building_flags: Dict[str, str] = {}
# project_id → 后台 asyncio.Task；强制重建必须 cancel，单靠 force_terminate 等不到 skill 返回
_running_tasks: Dict[str, asyncio.Task] = {}


def _spawn_pipeline_task(project_id: str, coro: Any) -> asyncio.Task:
    """登记本项目唯一后台任务；结束时自动摘掉。

    Args:
        project_id: 项目 ID。
        coro: 要跑的协程。
    """
    task = asyncio.create_task(coro)

    def _clear(done: asyncio.Task) -> None:
        if _running_tasks.get(project_id) is done:
            _running_tasks.pop(project_id, None)

    _running_tasks[project_id] = task
    task.add_done_callback(_clear)
    return task


def _stage_token_alias_keys(stg: Any) -> tuple:
    """阶段对象 / store 行上可用于查找 ``stage_tokens`` 的别名键。"""
    if isinstance(stg, dict):
        return (
            stg.get("stage_id") or stg.get("id"),
            stg.get("output_artifact") or stg.get("artifact_key"),
            stg.get("skill_name"),
            stg.get("agent_id"),
        )
    return (
        getattr(stg, "id", None),
        getattr(stg, "output_artifact", None),
        getattr(stg, "skill_name", None),
        getattr(stg, "agent_id", None),
    )


def _lookup_stage_token_entry(bucket: Dict[str, Any], stg: Any) -> int:
    """按阶段别名（含 skill 模糊）取用量；与工厂页 lookupStageTokens 对齐。

    同一阶段常有 id/skill/artifact/agent 多键；取其中最大，避免先命中镜像键漏掉 skill 累加。

    Args:
        bucket: ``stage_tokens`` 字典。
        stg: 阶段配置或 store 行。

    Returns:
        该阶段 tokens；未命中为 0。
    """
    aliases = [str(a or "").strip() for a in _stage_token_alias_keys(stg) if str(a or "").strip()]
    best = 0
    for ak in aliases:
        entry = bucket.get(ak)
        if isinstance(entry, dict):
            best = max(best, int(entry.get("tokens") or 0))
        elif isinstance(entry, (int, float)):
            best = max(best, int(entry))
    # 为什么：ledger 常以 skill 名入账（如 app_page_generation），而阶段 id 是 canvas_node_N
    hints = [a.lower() for a in aliases if a]
    if not hints:
        return best
    for key, entry in bucket.items():
        low = str(key or "").lower()
        if not low:
            continue
        if not any(h == low or h in low or low in h for h in hints):
            continue
        if isinstance(entry, dict):
            best = max(best, int(entry.get("tokens") or 0))
        elif isinstance(entry, (int, float)):
            best = max(best, int(entry))
    return best


def _sum_tokens_from_stage_map(state: Dict[str, Any], stages: Any) -> int:
    """按阶段列表对 ``stage_tokens`` 去重求和（别名键不重复计）。

    Args:
        state: 含 ``stage_tokens`` 的流水线 state。
        stages: PipelineStageConfig / store 行可迭代（或空）。

    Returns:
        各阶段用量合计；无法解析时回退 ``tokens_used``。
    """
    bucket = state.get("stage_tokens")
    if not isinstance(bucket, dict) or not bucket:
        return int(state.get("tokens_used") or 0)
    stages_list = list(stages or [])
    if not stages_list:
        # 为什么：无 stages 时若把 bucket 全键相加，会把 prd/canvas_node_1/pm_agent
        # 等同值镜像计 3～4 遍（本 run 曾把 22k 虚报成 95k）。
        return int(state.get("tokens_used") or 0)
    total = 0
    for stg in stages_list:
        total += _lookup_stage_token_entry(bucket, stg)
    return total


# 与 builder._builder_tokens_budget / start.sh 对齐：六阶段工厂常超 100k
_BUILDER_TOKENS_FLOOR = 500_000


def _resolve_tokens_budget(config: Dict[str, Any], state: Dict[str, Any]) -> int:
    """续跑提预算：取 config / env / 已有 state / 地板的较大值。

    为什么：shell 里残留 ``AIPLAT_BUILDER_MAX_TOKENS=100000`` 时，start.sh 的
    ``${VAR:-500000}`` 不会抬升；若只信 env 会把本该 500k 的 run 又写成 100k。

    Args:
        config: platform 下发的 pipeline config。
        state: 当前 run state。

    Returns:
        正整数预算；至少 ``_BUILDER_TOKENS_FLOOR``。
    """
    import os

    cands: list = [_BUILDER_TOKENS_FLOOR]
    for raw in (
        (config or {}).get("tokens_budget"),
        os.getenv("AIPLAT_BUILDER_MAX_TOKENS"),
        (state or {}).get("tokens_budget"),
    ):
        try:
            n = int(raw or 0)
        except (TypeError, ValueError):
            n = 0
        if n > 0:
            cands.append(n)
    return max(cands)


def _ensure_tokens_budget_covers_usage(state: Dict[str, Any]) -> int:
    """熔断后继续/重做：若已用 ≥ 预算，自动抬预算，否则引擎立刻再 pause。

    Args:
        state: 可变 pipeline state（须已写好 ``tokens_used`` / ``tokens_budget``）。

    Returns:
        最终 ``tokens_budget``。
    """
    try:
        used = int(state.get("tokens_used") or 0)
    except (TypeError, ValueError):
        used = 0
    try:
        budget = int(state.get("tokens_budget") or 0)
    except (TypeError, ValueError):
        budget = 0
    if used <= 0:
        out = max(budget, _BUILDER_TOKENS_FLOOR) if budget > 0 else _BUILDER_TOKENS_FLOOR
        state["tokens_budget"] = out
        return out
    if budget <= 0 or used >= budget:
        # 至少再留 100k，或已用量一半，避免刚抬完又撞顶
        headroom = max(100_000, used // 2)
        raised = used + headroom
        state["tokens_budget"] = max(budget, raised, _BUILDER_TOKENS_FLOOR)
        state["_tokens_budget_auto_raised"] = True
    else:
        state["tokens_budget"] = max(budget, _BUILDER_TOKENS_FLOOR)
    return int(state.get("tokens_budget") or _BUILDER_TOKENS_FLOOR)


def _clear_building_flag(project_id: str, run_id: str) -> None:
    """仅当锁仍属于本 run 时释放，避免旧任务 finally 清掉新重建。

    Args:
        project_id: 项目 ID。
        run_id: 本任务的 run_id。
    """
    if _building_flags.get(project_id) == run_id:
        _building_flags.pop(project_id, None)


async def _stop_in_memory_engine(project_id: str) -> bool:
    """掐掉同项目内存中仍在跑的流水线任务 + PipelineEngine。

    为什么：DB phase 可能已是 failed/done，但 test_executor 仍在 wait_for；
    强制重建若只 POST /run 会叠跑并把内存打满。必须先 cancel 后台 Task。

    Args:
        project_id: 项目 ID。

    Returns:
        是否请求了取消或 force_terminate。
    """
    stopped = False
    task = _running_tasks.get(project_id)
    if task is not None and not task.done():
        stopped = True
        task.cancel()
        try:
            await asyncio.wait_for(task, timeout=3.0)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            # 预期：cancel/超时后继续 force_terminate，无需再抛
            _log.debug("pipeline task cancel wait settled for %s", project_id)
        except Exception:
            _log.debug("pipeline task cancel wait failed for %s", project_id, exc_info=True)
    if _running_tasks.get(project_id) is task:
        _running_tasks.pop(project_id, None)

    from core.api.core_facade import get_running_pipeline, unregister_pipeline

    existing = get_running_pipeline(project_id)
    if existing is not None:
        stopped = True
        try:
            existing.force_terminate()
        except Exception:
            _log.debug("force_terminate failed for %s", project_id, exc_info=True)
        try:
            unregister_pipeline(project_id)
        except Exception:
            _log.debug("unregister_pipeline failed for %s", project_id, exc_info=True)
    await asyncio.sleep(0.05)
    return stopped


def _emit_pipeline_session(
    *,
    session_id: str,
    run_id: str,
    event_type: str,
    payload: Dict[str, Any] | None = None,
    non_progress: bool = False,
) -> None:
    """Best-effort Session 进度事件（默认路径；失败不抛）。

    Args:
        session_id: project / session id。
        run_id: pipeline run id。
        event_type: Session 事件类型。
        payload: 附加载荷。
        non_progress: True 时不参与续跑判定。
    """
    try:
        from core.harness.execution.session_events import emit_session_event

        emit_session_event(
            session_id=str(session_id or ""),
            run_id=str(run_id or ""),
            event_type=str(event_type or ""),
            payload=dict(payload or {}),
            non_progress=bool(non_progress),
        )
    except Exception:
        _log.debug(
            "emit_session_event failed type=%s run=%s",
            event_type,
            run_id,
            exc_info=True,
        )


async def cleanup_orphaned_pipelines():
    """Startup: mark executing runs as failed, recover paused ones from DB.

    Paused/HITL pipelines are legitimate — user was about to approve/reject.
    They survive restart by rebuilding the PipelineEngine from saved state.
    """
    orphan_pairs: list[tuple[str, str]] = []
    stale_pairs: list[tuple[str, str]] = []
    recovery_fail_pairs: list[tuple[str, str, str]] = []
    try:
        store = get_pipeline_run_store()
        conn = store._get_conn()

        # 1. Mark truly orphaned (executing) pipelines as failed
        orphan_rows = conn.execute(
            "SELECT run_id, project_id FROM pipeline_runs WHERE phase = 'executing'"
        ).fetchall()
        for row in orphan_rows or []:
            try:
                if isinstance(row, dict):
                    rid = str(row.get("run_id") or "")
                    sid = str(row.get("project_id") or "")
                else:
                    # sqlite3.Row / tuple
                    rid = str(row[0] or "")
                    sid = str(row[1] or "")
            except Exception:
                rid, sid = "", ""
            if rid:
                orphan_pairs.append((rid, sid))
        conn.execute(
            "UPDATE pipeline_runs SET phase='failed', error_message='系统重启, 流水线中断' "
            "WHERE phase = 'executing'"
        )
        count = conn.total_changes
        if count:
            _log.warning("Orphan cleanup: %d executing pipeline(s) marked as failed", count)
        # 2. Recover paused (HITL) pipelines — only latest per project
        paused_runs = store.list_paused_runs()
        if paused_runs:
            # Deduplicate: keep only the most recent paused run per project
            latest_per_project: Dict[str, dict] = {}
            for run in paused_runs:
                pid = run["project_id"]
                if pid not in latest_per_project or run.get("updated_at", "") > latest_per_project[pid].get("updated_at", ""):
                    latest_per_project[pid] = run
            # Mark stale paused runs as expired (keep only latest per project)
            for run in paused_runs:
                if run["run_id"] != latest_per_project.get(run["project_id"], {}).get("run_id"):
                    conn.execute(
                        "UPDATE pipeline_runs SET phase='expired', error_message='旧暂停记录已清理', "
                        "_hitl_stage_id='', _hitl_phase_name='', _hitl_output_artifact='' "
                        "WHERE run_id = ?", (run["run_id"],)
                    )
                    stale_pairs.append(
                        (str(run.get("run_id") or ""), str(run.get("project_id") or ""))
                    )
            to_recover = list(latest_per_project.values())
            _log.warning("Orphan recovery: %d paused pipeline(s) to rebuild (filtered from %d)",
                len(to_recover), len(paused_runs))
            from core.api.core_facade import (
                create_pipeline_engine, register_pipeline,
            )
            from core.schemas_builder import PipelineStageConfig, PipelineConfig  # P0-A2 回归修复: PipelineConfig 未 import 致 NameError
            from core.api.core_facade import best_model_for_purpose  # P0-A2: 经 CoreFacade

            for run in to_recover:
                run_id = run["run_id"]
                project_id = run["project_id"]
                try:
                    # Rebuild stage config from saved DB records
                    stage_rows = store.load_stages_config(run_id)
                    stages = []
                    from core.schemas_builder import pipeline_stage_from_store_row

                    for sr in stage_rows:
                        # Only stage-config rows (canvas_node_*) carry agent_id;
                        # artifact/progress rows (prd, test_cases, skill_name, …) are
                        # noise here and must be skipped, otherwise the stage list
                        # becomes misaligned with _current_stage_idx.
                        if not sr.get("agent_id"):
                            continue
                        stages.append(pipeline_stage_from_store_row(sr))

                    if not stages:
                        _log.warning("Recovery: no stages for run %s, marking as failed", run_id)
                        conn.execute(
                            "UPDATE pipeline_runs SET phase='failed', error_message='恢复失败: 无阶段配置' "
                            "WHERE run_id = ?", (run_id,)
                        )
                        recovery_fail_pairs.append(
                            (str(run_id), str(project_id), "no_stages")
                        )
                        continue

                    try:
                        _rb = int(run.get("tokens_budget") or 0)
                    except (TypeError, ValueError):
                        _rb = 0
                    _rec_budget = _resolve_tokens_budget({}, {"tokens_budget": _rb})
                    pipeline_config = PipelineConfig(
                        stages=stages,
                        max_tokens_per_run=_rec_budget,
                        max_retry_attempts=3,
                    )

                    engine = create_pipeline_engine(
                        config=pipeline_config,
                        model=best_model_for_purpose("chat"),
                    )
                    engine._persist_callback = _make_store_callback(run_id, store)  # guard_undefined_names 修复

                    # Load saved state
                    saved_state = store.get_full_state_from_run_id(run_id)
                    engine._state = dict(saved_state)
                    engine._state.setdefault("phase", "paused")
                    engine._state.setdefault("project_id", project_id)
                    engine._state.setdefault("_current_stage_idx", run.get("current_stage_idx", 0))

                    # Register and resume in background
                    register_pipeline(project_id, engine)
                    asyncio.create_task(engine._resume_from_hitl())
                    _log.warning("Recovery: pipeline %s re-registered, HITL active", project_id)

                except Exception:
                    _log.warning("Recovery failed for run %s", run_id, exc_info=True)
                    conn.execute(
                        "UPDATE pipeline_runs SET phase='failed', error_message='恢复失败' "
                        "WHERE run_id = ?", (run_id,)
                    )
                    recovery_fail_pairs.append(
                        (str(run_id), str(project_id), "exception")
                    )

        else:
            _log.info("Orphan recovery: no paused pipelines found")

        conn.commit()
        # 为什么：commit 后再写 Session，避免与本 conn 写锁争用导致 emit 静默失败
        for rid, sid in orphan_pairs:
            _emit_pipeline_session(
                session_id=sid,
                run_id=rid,
                event_type="pipeline_failed",
                payload={
                    "action": "orphan_cleanup",
                    "source": "cleanup_orphaned_pipelines",
                    "error": "系统重启, 流水线中断",
                },
            )
        for rid, sid in stale_pairs:
            if not rid:
                continue
            _emit_pipeline_session(
                session_id=sid,
                run_id=rid,
                event_type="pipeline_cancelled",
                payload={
                    "action": "stale_paused_expired",
                    "source": "cleanup_orphaned_pipelines",
                },
                non_progress=True,
            )
        for rid, sid, reason in recovery_fail_pairs:
            if not rid:
                continue
            _emit_pipeline_session(
                session_id=sid,
                run_id=rid,
                event_type="pipeline_failed",
                payload={
                    "action": "orphan_recovery_failed",
                    "source": "cleanup_orphaned_pipelines",
                    "reason": reason,
                },
            )
    except Exception:
        _log.warning("Orphan cleanup/recovery failed", exc_info=True)


def _make_store_callback(run_id: str, store):
    """Create a persist_callback that writes progress + artifacts to PipelineRunStore."""

    def _cb(state: dict):
        try:
            import json as _json
            # 为什么：强制重建后旧引擎仍可能晚到 persist；若 bump 旧 run.updated_at，
            # get_run_by_project 会把旧产物顶回前端，表现为「第一次重建像续跑」。
            _row = None
            try:
                _row = store.get_run_by_id(run_id)
                _db_phase = str((_row or {}).get("phase") or "")
                if _db_phase in ("cancelled", "expired"):
                    return
                _pid = str(
                    (_row or {}).get("project_id")
                    or state.get("project_id")
                    or ""
                )
                _owner = _building_flags.get(_pid) if _pid else None
                # __pending__ = 正在掐旧开新：禁止任何旧 run 再写；仅新 run_id 可写
                if _owner == "__pending__":
                    return
                if _owner and _owner != run_id:
                    return
            except Exception:
                _log.debug("persist ownership check failed", exc_info=True)
            _phase = state.get("phase", "executing")
            # P2-A1: append-only event log (dual-write, backward compatible)
            try:
                # Phase B：进度事件经 Session 门面（禁止旁路直写 append_run_event）
                from core.harness.execution.session_events import emit_session_event

                from core.harness.execution.session_events import stall_domain_for_error

                _evt_type = {
                    "done": "pipeline_finished",
                    "failed": "pipeline_failed",
                    "cancelled": "pipeline_cancelled",
                    "paused": "pipeline_paused",
                    "review": "pipeline_hitl",
                    "executing": "pipeline_progress",
                }.get(_phase, "pipeline_progress")
                _err = str(
                    state.get("error_message") or state.get("error") or ""
                )
                _live_tokens = int(state.get("tokens_used") or 0) + int(
                    state.get("_stage_tokens_used") or 0
                )
                _payload = {
                    "phase": _phase,
                    "current_stage_idx": state.get("_current_stage_idx", 0),
                    "pass_rate": state.get("pass_rate", 0.0),
                    "tokens_used": _live_tokens,
                }
                if _err:
                    _payload["error"] = _err
                # B-Hard：失败/HITL 注入 stall_domain，便于卡在 llm/tool/policy 可区分
                if _phase in ("failed", "cancelled", "review", "paused") or _err:
                    _stall = stall_domain_for_error(_err)
                    if _stall:
                        _payload["stall_domain"] = _stall
                emit_session_event(
                    session_id=str(state.get("session_id") or ""),
                    run_id=run_id,
                    event_type=_evt_type,
                    stage_id=str(state.get("_current_stage_idx", "")),
                    payload=_payload,
                )
            except Exception as _e:  # noqa: BLE001
                import logging as _lg
                _lg.getLogger(__name__).debug("emit_session_event failed: %s", _e)
            # v3.2: Atomic update — phase + HITL + progress in ONE SQL transaction
            _st_map = state.get("stage_tokens")
            _tokens_json = ""
            _live_map: Dict[str, Any] = {}
            if isinstance(_st_map, dict) and _st_map:
                try:
                    _live_map = dict(_st_map)
                    _db_raw = str((_row or {}).get("tokens_json") or "")
                    if _db_raw:
                        try:
                            _db_map = _json.loads(_db_raw)
                        except (TypeError, ValueError):
                            _db_map = {}
                        if isinstance(_db_map, dict):
                            _merged = dict(_db_map)
                            for _k, _v in _live_map.items():
                                if not isinstance(_v, dict):
                                    _merged[_k] = _v
                                    continue
                                _prev = _merged.get(_k) if isinstance(_merged.get(_k), dict) else {}
                                _merged[_k] = {
                                    **_prev,
                                    **_v,
                                    "tokens": max(
                                        int(_prev.get("tokens") or 0),
                                        int(_v.get("tokens") or 0),
                                    ),
                                }
                                if not _merged[_k].get("model") and _prev.get("model"):
                                    _merged[_k]["model"] = _prev["model"]
                            _live_map = _merged
                    _tokens_json = _json.dumps(_live_map, ensure_ascii=False)
                except (TypeError, ValueError):
                    _tokens_json = ""
                    _live_map = {}
            # 为什么：tokens_used+_stage_tokens_used 会与分阶段表脱节；以去重阶段合计为准
            _from_map = 0
            _stages_cfg: list = []
            try:
                _stages_cfg = store.load_stages_config(run_id) or []
                _from_map = _sum_tokens_from_stage_map(
                    {"stage_tokens": _live_map or _st_map, "tokens_used": 0},
                    _stages_cfg,
                )
            except Exception:
                _from_map = 0
                _stages_cfg = []
            _live_tokens = max(
                int(state.get("tokens_used") or 0),
                int(state.get("_stage_tokens_used") or 0),
                int(_from_map or 0),
            )
            # 为什么：HITL 暂停时若 state 丢了 stage_tokens，不得把 DB 已有 tokens_used 刷成 0
            try:
                _db_tok = int((_row or {}).get("tokens_used") or 0)
            except (TypeError, ValueError):
                _db_tok = 0
            if _live_tokens <= 0 and _db_tok > 0:
                _tokens_used_arg = -1  # skip column update
            elif _from_map > 0 and _stages_cfg:
                # 有阶段表时写回去重合计，纠正别名全加造成的虚高（勿再 max 死锁旧 95k）
                _tokens_used_arg = max(
                    int(_from_map),
                    int(state.get("_stage_tokens_used") or 0),
                )
            else:
                _tokens_used_arg = max(_live_tokens, _db_tok)
            if _tokens_used_arg >= 0:
                state["tokens_used"] = _tokens_used_arg
            try:
                _cost = float(state.get("cost_used_usd") or 0.0)
            except (TypeError, ValueError):
                _cost = -1.0
            try:
                _budget_arg = int(state.get("tokens_budget") or 0)
            except (TypeError, ValueError):
                _budget_arg = 0
            # 为什么：预算只升不降——引擎/旧 env 残留 100k 不得把已抬到 500k 的 DB 写回去
            try:
                _db_budget = int((_row or {}).get("tokens_budget") or 0)
            except (TypeError, ValueError):
                _db_budget = 0
            if _budget_arg > 0:
                _budget_arg = max(_budget_arg, _db_budget, _BUILDER_TOKENS_FLOOR)
                state["tokens_budget"] = _budget_arg
            store.atomic_update_phase_and_hitl(
                run_id,
                phase=_phase,
                current_stage_idx=state.get("_current_stage_idx", 0),
                pass_rate=state.get("pass_rate", 0.0),
                hitl_stage_id=state.get("_hitl_stage_id", ""),
                hitl_phase_name=state.get("_hitl_phase_name", "review"),
                hitl_output_artifact=state.get("_hitl_output_artifact", ""),
                error=state.get("error_message", state.get("error", "")),
                _progress_json=_json.dumps(state.get("_progress", {})),
                output_dir=state.get("output_dir", ""),
                app_name=str(state.get("app_name") or ""),
                description=str(state.get("description") or ""),
                tokens_used=_tokens_used_arg,
                tokens_json=_tokens_json,
                cost_used_usd=_cost,
                tokens_budget=_budget_arg if _budget_arg > 0 else -1,
            )

            # Write per-artifact progress (state keys with raw_output are artifacts)
            import os as _osp
            _out_dir = state.get("output_dir", "")
            # HITL 暂停时强制再落一次待审产物（防 path 空文件导致工厂「阶段产出」空白）
            _hitl_art = str(state.get("_hitl_output_artifact") or "").strip()
            _art_items = [
                (k, v)
                for k, v in state.items()
                if isinstance(v, dict) and v.get("raw_output")
            ]
            if _hitl_art and _phase in ("paused", "review"):
                _hv = state.get(_hitl_art)
                if isinstance(_hv, dict) and _hv.get("raw_output"):
                    if not any(k == _hitl_art for k, _ in _art_items):
                        _art_items.append((_hitl_art, _hv))
            for key, val in _art_items:
                stage_id = key.replace("_", "-")  # prd, architecture, etc → stage ids
                _fpath = _osp.path.join(_out_dir, f"{key}.json") if _out_dir else ""
                _raw = str(val.get("raw_output", "") or "")
                # 落盘（best-effort）；HITL 待审产物必须内联正文，禁止只存可失效路径
                if _out_dir and _raw:
                    try:
                        _osp.makedirs(_out_dir, exist_ok=True)
                        with open(_fpath, "w", encoding="utf-8") as _wf:
                            _wf.write(_raw[:50000])
                    except Exception:
                        _log.debug("persist write artifact file failed key=%s", key, exc_info=True)
                _is_hitl_art = bool(
                    _hitl_art and key == _hitl_art and _phase in ("paused", "review")
                )
                if _is_hitl_art and _raw:
                    artifact_out = _raw[:50000]
                elif _fpath and _osp.path.isfile(_fpath):
                    artifact_out = _fpath
                else:
                    artifact_out = _raw[:50000]
                store.upsert_stage(
                    run_id, stage_id,
                    status="completed",
                    artifact_key=key,
                    artifact_output=artifact_out,
                    elapsed_sec=float(val.get("elapsed_sec", 0) or 0),
                )

            # Write health reports (_health_report_{stage_id} keys)
            for key, val in state.items():
                if key.startswith("_health_report_") and isinstance(val, dict):
                    store.upsert_stage(
                        run_id, key,
                        status="completed",
                        artifact_key=key,
                        artifact_output="",
                        elapsed_sec=0,
                        progress=val,
                    )

            # Write _progress as stage progress
            progress = state.get("_progress")
            if progress and isinstance(progress, dict):
                stage_id = progress.get("stage", "current")
                store.upsert_stage(
                    run_id, stage_id,
                    status=progress.get("status", "running"),
                    progress=progress,
                )

        except Exception:
            _log.debug("persist callback failed", exc_info=True)

    return _cb


def _load_pipeline_stages(run_id: str, store, stages_raw=None) -> list:
    """Load PipelineStageConfig list without constructing an LLM adapter.

    Args:
        run_id: pipeline run id.
        store: pipeline run store.
        stages_raw: optional fresh team stage dicts from platform.

    Returns:
        Stage config list (may be empty).
    """
    from core.schemas_builder import PipelineStageConfig

    stages = []
    if stages_raw:
        from core.harness.execution.team_planner import _ensure_capability_profile

        for s in stages_raw:
            if isinstance(s, dict):
                _ensure_capability_profile(s)
                stages.append(PipelineStageConfig(**s))
    else:
        from core.schemas_builder import pipeline_stage_from_store_row

        for sr in store.load_stages_config(run_id):
            if not sr.get("agent_id"):
                continue
            stages.append(pipeline_stage_from_store_row(sr))
    return stages


def _reconstruct_engine(
    project_id: str,
    run_id: str,
    store,
    stages_raw=None,
    *,
    tokens_budget: int = 0,
):
    """Rebuild a PipelineEngine from saved DB state + optional fresh stage config.

    Used by stage-level operations (regenerate/rollback/resume) so the engine
    runs on Core (single authority) with the upstream artifacts preserved.

    When `stages_raw` is provided (fresh team config from platform), use it;
    otherwise fall back to the stage records saved in the store.

    Why: ``best_model_for_purpose`` / adapter create can take 10s+; callers that
    must return HTTP accepted immediately should load stages + state first and
    call this inside the spawned background task.

    Args:
        project_id: 项目 ID。
        run_id: 运行 ID。
        store: pipeline run store。
        stages_raw: 可选新鲜阶段配置。
        tokens_budget: 熔断后已抬高的预算；须写入 ``max_tokens_per_run``，
            否则引擎仍按 env/旧 DB 的 100k 立刻再 pause。
    """
    from core.api.core_facade import create_pipeline_engine
    from core.schemas_builder import PipelineConfig  # P0-A2 回归修复: PipelineConfig 未 import 致 NameError
    from core.api.core_facade import best_model_for_purpose  # P0-A2: 经 CoreFacade

    stages = _load_pipeline_stages(run_id, store, stages_raw)
    if not stages:
        return None

    run = store.get_run(run_id) or {}
    import os as _os_budget

    try:
        _env_b = int(_os_budget.getenv("AIPLAT_BUILDER_MAX_TOKENS") or 0)
    except (TypeError, ValueError):
        _env_b = 0
    try:
        _run_b = int(run.get("tokens_budget") or 0)
    except (TypeError, ValueError):
        _run_b = 0
    try:
        _pass_b = int(tokens_budget or 0)
    except (TypeError, ValueError):
        _pass_b = 0
    _max_tok = max(n for n in (_env_b, _run_b, _pass_b, _BUILDER_TOKENS_FLOOR) if n > 0)
    pipeline_config = PipelineConfig(
        stages=stages,
        max_tokens_per_run=_max_tok,
        max_retry_attempts=3,
    )
    engine = create_pipeline_engine(
        config=pipeline_config,
        model=best_model_for_purpose("chat"),
    )
    engine._persist_callback = _make_store_callback(run_id, store)  # P0-A2 回归修复: 经 CoreFacade 构造后挂回调
    saved_state = store.get_full_state_from_run_id(run_id)
    engine._state = dict(saved_state or {})
    return engine


@router.post("/run")
async def pipeline_run(request: Request) -> Dict[str, Any]:
    """Trigger a pipeline run. Returns 202 with run_id immediately.

    Args:
        request: request 参数。
    """
    try:
        body = await request.json()
    except Exception:
        body = {}

    project_id = str(body.get("project_id", "") or "")
    if not project_id:
        raise HTTPException(status_code=400, detail="project_id is required")

    # ── v3.1: prevent duplicate concurrent runs（replace=强制重建：先掐旧再开新）──
    replace = bool(body.get("replace"))
    # 为什么：先占 __pending__ 再 stop，堵住旧 HITL 唤醒后的 persist 窗口
    if replace:
        _building_flags[project_id] = "__pending__"
        await _stop_in_memory_engine(project_id)
    elif _building_flags.get(project_id) or _running_tasks.get(project_id) is not None:
        return {"status": "conflict", "detail": "已有正在执行的流水线, 请稍后重试"}
    else:
        from core.api.core_facade import get_running_pipeline

        if get_running_pipeline(project_id) is not None:
            return {
                "status": "conflict",
                "detail": "已有内存中运行的流水线, 请强制重建",
            }
        _building_flags[project_id] = "__pending__"

    store = get_pipeline_run_store()

    # Check for existing active run（HITL paused 也算占用；replace 时一并取消）
    existing = store.get_run_by_project(project_id)
    _existing_phase = str((existing or {}).get("phase") or "")
    _active_phases = ("executing", "paused", "awaiting_approval", "review")
    if existing and _existing_phase in _active_phases:
        if replace:
            try:
                store.update_run_phase(existing["run_id"], "cancelled")
            except Exception:
                _log.debug("mark old run cancelled failed", exc_info=True)
        elif _existing_phase == "executing":
            _building_flags.pop(project_id, None)
            return {
                "status": "conflict",
                "run_id": existing["run_id"],
                "detail": "Pipeline already running for this project",
            }
        else:
            # paused HITL：禁止叠跑，须强制重建
            _building_flags.pop(project_id, None)
            return {
                "status": "conflict",
                "run_id": existing["run_id"],
                "detail": "Pipeline paused for HITL; use force rebuild (replace=true)",
            }

    run_id = f"run_{uuid.uuid4().hex[:12]}"
    _building_flags[project_id] = run_id
    config = body.get("config", {}) if isinstance(body.get("config"), dict) else {}
    stages_raw = config.get("stages", [])
    # 为什么：新建 run 也须 max(config, env)，避免仅写 config=0/旧 50k 而进程已抬到 100k
    _budget = _resolve_tokens_budget(config, {})

    store.create_run(
        run_id=run_id,
        project_id=project_id,
        total_stages=len(stages_raw),
        tokens_budget=_budget,
    )

    # Pre-create stage records with full config for restart recovery
    from core.schemas_builder import extract_stage_persist_config

    for i, s in enumerate(stages_raw[:]):
        if isinstance(s, dict):
            store.upsert_stage(
                run_id, s.get("id", f"stage_{i}"),
                stage_idx=i,
                agent_id=s.get("agent_id", ""),
                skill_name=s.get("skill_name", ""),
                status="pending",
                output_artifact=s.get("output_artifact", ""),
                hitl=bool(s.get("hitl", False)),
                hitl_phase=str(s.get("hitl_phase", "")),
                agent_name=str(s.get("agent_name", "")),
                input_artifacts=",".join(s.get("input_artifacts", []) or []),
                config=extract_stage_persist_config(s),
            )

    # Enqueue pipeline execution via background task
    _persist = _make_store_callback(run_id, store)

    async def _execute_pipeline():
        try:
            from core.api.core_facade import create_pipeline_engine
            from core.schemas_builder import PipelineStageConfig, PipelineConfig  # P0-A2 回归修复: PipelineConfig 未 import 致 NameError
            from core.harness.execution.team_planner import _ensure_capability_profile
            from core.api.core_facade import best_model_for_purpose  # P0-A2: 经 CoreFacade

            stages = []
            for s in stages_raw:
                if isinstance(s, dict):
                    _ensure_capability_profile(s)  # guarantee all core capabilities
                    stages.append(PipelineStageConfig(**s))

            pipeline_config = PipelineConfig(
                stages=stages,
                max_tokens_per_run=_budget,
                max_retry_attempts=3,
            )
            engine = create_pipeline_engine(
                config=pipeline_config,
                model=best_model_for_purpose("chat"),
            )
            engine._persist_callback = _persist  # guard_undefined_names 修复
            state: Dict[str, Any] = {
                "session_id": run_id,
                "phase": "executing",
                "iteration": 1,
                "max_iterations": 3,
                "tokens_used": 0,
                "tokens_budget": _budget,
                "output_dir": config.get("output_dir", ""),
                "description": config.get("description", ""),
                "app_name": config.get("app_name", ""),
                "pass_rate": 0.0,
                "issues": {},
                "context": {},
                # L2 — imported existing-code context (platform assembles; engine injects)
                "imported_repo": config.get("imported_repo") or None,
                "skip_pytest_gate": bool(config.get("skip_pytest_gate", False)),
            }
            if config.get("pm_chat_history"):
                state["pm_chat_history"] = config.get("pm_chat_history")
            # Oversight writing profile (concise handoff / HITL prose)
            if config.get("writing_profile") not in (None, ""):
                state["writing_profile"] = str(config.get("writing_profile"))
            if config.get("coding_intensity") not in (None, ""):
                state["coding_intensity"] = str(config.get("coding_intensity"))
            if isinstance(config.get("bloat_baseline"), dict):
                state["_bloat_baseline"] = config.get("bloat_baseline")

            # Rebuild / start with confirmed PRD: attach as prd_data baseline.
            # PM still regenerates (overwrite); context inject locks scope to dialogue.
            from core.harness.execution.prd_quality_gate import seed_confirmed_prd_into_state
            seed_confirmed_prd_into_state(state, config.get("prd_data"))

            # ── v3.1: Event-driven engine — run() handles full lifecycle incl HITL ──
            await engine.run(project_id, state)
        except asyncio.CancelledError:
            _clear_building_flag(project_id, run_id)
            raise
        except Exception as e:
            _log.error("Pipeline %s failed: %s", run_id, str(e)[:500], exc_info=True)
            store.update_run_phase(run_id, "failed", str(e)[:500])
            _emit_pipeline_session(
                session_id=str(project_id),
                run_id=str(run_id),
                event_type="pipeline_failed",
                payload={
                    "action": "execute_failed",
                    "source": "pipeline.run",
                    "error": str(e)[:500],
                },
            )
        finally:
            _clear_building_flag(project_id, run_id)

    _building_flags[project_id] = run_id
    _spawn_pipeline_task(project_id, _execute_pipeline())

    return {"status": "accepted", "run_id": run_id}


@router.get("/{project_id}/state")
async def pipeline_state(project_id: str) -> Dict[str, Any]:
    """Return aggregated pipeline state for frontend polling.

    Args:
        project_id: project 标识。
    """
    store = get_pipeline_run_store()
    state = store.get_full_state(project_id)

    if state.get("phase") == "idle":
        return {"project_id": project_id, "phase": "idle", "state": {}}

    resp = {
        "project_id": project_id,
        "phase": state.get("phase", "idle"),
        "state": state,
    }
    # P2-A1 phase 2: attach the event-sourced (folded) view for audit cross-check
    try:
        run_id = state.get("run_id") or state.get("_run_id") or ""
        if run_id:
            derived = store.replay_run_events(run_id)
            if derived:
                resp["event_derived"] = derived
    except Exception as _e:  # noqa: BLE001
        import logging as _lg
        _lg.getLogger(__name__).debug("replay_run_events failed: %s", _e)
    return resp


@router.post("/{project_id}/hitl-resolve")
async def pipeline_hitl_resolve(project_id: str, request: Request) -> Dict[str, Any]:
    """v3.3: Resolve a HITL pause — approve or reject. Works cross-worker via DB fallback.

    Args:
        project_id: project 标识。
        request: request 参数。
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    action = str(body.get("action", "approve")).lower()
    feedback = str(body.get("feedback", ""))

    from core.api.core_facade import get_running_pipeline

    engine = get_running_pipeline(project_id)
    if engine:
        # Direct path: engine is on this worker
        if action == "approve":
            engine.approve(feedback)
        elif action == "reject":
            engine.reject(feedback)
        else:
            raise HTTPException(status_code=400, detail=f"Unknown action: {action}")
        # 为什么：默认路径 — 本机 HITL resolve 亦登记 Session（与 DB 路径对称）
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(project_id)
            note_external_resume(
                sid,
                source="pipeline.hitl_resolve",
                run_id=sid,
                extra={"action": action, "via": "direct"},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on pipeline.hitl_resolve",
                exc_info=True,
            )
        return {"status": "resolved", "project_id": project_id, "action": action}

    # Cross-worker fallback: write action (+ reject feedback) to DB — engine polls it
    store = get_pipeline_run_store()
    ok = store.write_hitl_action(project_id, action, feedback=feedback)
    if ok:
        # 为什么：跨 worker 时本机无 engine._audit_hitl，须直接写 Session
        try:
            from core.harness.execution.session_events import emit_session_event

            run = store.get_run_by_project(project_id) or {}
            emit_session_event(
                session_id=str(project_id),
                run_id=str(run.get("run_id") or ""),
                event_type="pipeline_hitl",
                payload={
                    "action": f"hitl_{action}",
                    "actor": "http.hitl-resolve",
                    "detail": feedback[:200] if feedback else "",
                    "via": "db",
                },
            )
        except Exception:
            import logging as _lg

            _lg.getLogger(__name__).debug(
                "emit_session_event failed on hitl-resolve db path",
                exc_info=True,
            )
        return {"status": "resolved", "project_id": project_id, "action": action,
                "via": "db"}
    raise HTTPException(status_code=404, detail="No active paused pipeline for this project")


@router.post("/{project_id}/cancel")
async def pipeline_cancel(project_id: str) -> Dict[str, Any]:
    """Cancel a running pipeline.

    Args:
        project_id: project 标识。
    """
    store = get_pipeline_run_store()
    run = store.get_run_by_project(project_id)

    stopped = await _stop_in_memory_engine(project_id)
    _building_flags.pop(project_id, None)

    if not run:
        return {
            "status": "ok" if stopped else "not_found",
            "detail": "stopped in-memory engine" if stopped else "No pipeline for this project",
        }

    rid = str(run["run_id"])
    # 为什么：默认路径 — 走 cancel_pipeline（含 Session pipeline_cancelled），再落 phase
    try:
        from core.api.core_facade import cancel_pipeline

        cancel_pipeline(rid)
    except Exception:
        import logging as _lg

        _lg.getLogger(__name__).debug(
            "cancel_pipeline failed on project cancel; falling back to phase update",
            exc_info=True,
        )
        try:
            from core.harness.execution.session_events import emit_session_event

            emit_session_event(
                session_id=str(project_id),
                run_id=rid,
                event_type="pipeline_cancelled",
                payload={
                    "action": "cancel_requested",
                    "source": "pipeline.project_cancel",
                },
            )
        except Exception:
            _lg.getLogger(__name__).debug(
                "emit_session_event failed on project cancel fallback",
                exc_info=True,
            )
    store.update_run_phase(rid, "cancelled")
    return {"status": "ok", "detail": "Pipeline cancelled", "run_id": rid}


@router.post("/{project_id}/stage-operation")
async def pipeline_stage_operation(project_id: str, request: Request) -> Dict[str, Any]:
    """Non-blocking stage-level restart on Core (single authority).

    Args:
        project_id: project 标识。
        request: request 参数。
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    op = str(body.get("op", "")).lower()
    stage_id = str(body.get("stage_id", "") or "")
    feedback = str(body.get("feedback", "") or "")
    config = body.get("config", {}) if isinstance(body.get("config"), dict) else {}
    preserve_artifacts = body.get("preserve_artifacts") or []
    if not isinstance(preserve_artifacts, list):
        preserve_artifacts = []
    preserve_set = {str(x).strip() for x in preserve_artifacts if str(x).strip()}

    if op not in ("regenerate", "rollback", "resume"):
        raise HTTPException(status_code=400, detail=f"Unknown op: {op}")

    store = get_pipeline_run_store()
    run = store.get_run_by_project(project_id)
    if not run:
        raise HTTPException(status_code=404, detail="No pipeline run for this project")
    run_id = run["run_id"]

    # 为什么：默认路径 — stage-operation（含 resume）登记 Session 事件面
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(project_id),
            source="pipeline.stage_operation",
            run_id=str(run_id),
            extra={"op": op, "stage_id": stage_id},
        )
    except Exception:
        _log.debug(
            "note_external_resume failed on stage-operation", exc_info=True
        )

    # Stop any existing running/paused engine to avoid double-run
    await _stop_in_memory_engine(project_id)
    _building_flags.pop(project_id, None)

    stages_raw = config.get("stages", [])
    # Why: HTTP must return accepted in ms. Reconstructing the engine calls
    # best_model_for_purpose (often 10s+) and made Platform's 60s client time out
    # while the UI stayed on incomplete with no stage progress table.
    stages = _load_pipeline_stages(run_id, store, stages_raw or None)
    if not stages:
        raise HTTPException(status_code=500, detail="Failed to load pipeline stages")

    state = dict(store.get_full_state_from_run_id(run_id) or {})
    state["session_id"] = run_id
    state["project_id"] = project_id
    # Carry over runtime config fields (needed by stage execution + artifact persistence)
    state["output_dir"] = config.get("output_dir", state.get("output_dir", ""))
    state["description"] = config.get("description", state.get("description", ""))
    state["app_name"] = config.get("app_name", state.get("app_name", ""))
    state["tokens_budget"] = _resolve_tokens_budget(config, state)
    state.setdefault("iteration", 1)
    state.setdefault("max_iterations", 3)
    state.setdefault("pass_rate", 0.0)
    state.setdefault("issues", {})
    state.setdefault("context", {})

    # Resolve target index by stage id / output_artifact / agent_id
    target_idx = 0
    for i, s in enumerate(stages):
        if stage_id and stage_id in (s.id, getattr(s, "output_artifact", ""), getattr(s, "agent_id", "")):
            target_idx = i
            break

    # Clear target + downstream artifacts for regenerate/rollback.
    # preserve_artifacts (e.g. test_cases) stay frozen so qa_agent skips re-LLM.
    if op in ("regenerate", "rollback"):
        for i in range(target_idx, len(stages)):
            key = getattr(stages[i], "output_artifact", "") or ""
            if key and key in preserve_set:
                art = state.get(key)
                if isinstance(art, str) and art.strip():
                    state[key] = {
                        "raw_output": art,
                        "source": "frozen_one_click_fix",
                    }
                elif isinstance(art, dict) and art:
                    state[key] = {**art, "source": "frozen_one_click_fix"}
                state[f"_stage_{stages[i].id}_done"] = True
                continue
            if key:
                state.pop(key, None)
            state.pop(f"_stage_{stages[i].id}_done", None)
        state.pop("_progress", None)
    if op == "resume" and 0 <= target_idx < len(stages):
        # Why: failed agent_app often left as {raw_output: "Model error:…"}; without
        # clearing, resume can look "done" while still showing the same error.
        _t = stages[target_idx]
        _key = str(getattr(_t, "output_artifact", "") or "").strip()
        _art = state.get(_key) if _key else None
        _raw = ""
        if isinstance(_art, dict):
            _raw = str(_art.get("error") or _art.get("raw_output") or "")
        elif isinstance(_art, str):
            _raw = _art
        if _raw.startswith("Model error:") or _raw.startswith("STAGE_ERROR:") or (
            isinstance(_art, dict) and str(_art.get("loop_state") or "") == "error"
        ):
            if _key:
                state.pop(_key, None)
            state.pop(f"_stage_{getattr(_t, 'id', '')}_done", None)
            state.pop("_progress", None)
    if op == "regenerate" and feedback:
        state["_reject_feedback"] = feedback

    state["_current_stage_idx"] = target_idx
    state["phase"] = "executing"
    # 为什么：续跑不得把 tokens_used 清零——分阶段表仍含上游用量，清零会导致
    # 「本 run 59k」与「10+13+20+28=71k」对不上，且熔断预算显示仍用旧 DB 列。
    # 重建：清下游 stage_tokens 后按剩余阶段重算；续跑：保留并与分阶段表取较大值。
    if op in ("regenerate", "rollback"):
        _bucket = state.get("stage_tokens")
        if isinstance(_bucket, dict):
            for i in range(target_idx, len(stages)):
                _stg = stages[i]
                for _alias in (
                    getattr(_stg, "id", None),
                    getattr(_stg, "output_artifact", None),
                    getattr(_stg, "skill_name", None),
                    getattr(_stg, "agent_id", None),
                ):
                    _ak = str(_alias or "").strip()
                    if _ak:
                        _bucket.pop(_ak, None)
        state["tokens_used"] = _sum_tokens_from_stage_map(state, stages[:target_idx])
    else:
        _kept = int(state.get("tokens_used") or 0)
        _from_map = _sum_tokens_from_stage_map(state, stages)
        state["tokens_used"] = max(_kept, _from_map)
    # 为什么：已用 277k / 预算 100k 时只清 fuse 会立刻再 pause；须先抬预算
    _budget_before = int(state.get("tokens_budget") or 0)
    _ensure_tokens_budget_covers_usage(state)
    _budget_raised = bool(state.get("_tokens_budget_auto_raised"))
    # 提预算后续跑：清掉 cost_fuse 标记，否则 UI 仍像熔断
    state.pop("cost_fuse_pause", None)
    if str(state.get("pause_reason") or "") == "cost_fuse":
        state.pop("pause_reason", None)
    state.pop("_cost_fuse", None)
    state.pop("error", None)
    state.pop("error_message", None)
    state.pop("_hitl_stage_id", None)
    state.pop("_hitl_output_artifact", None)
    state.pop("_hitl_phase_name", None)
    # 检查点里若残留旧 budget，wake 恢复会盖回 100k → 再熔断
    _ck = state.get("_checkpoints")
    if isinstance(_ck, list) and _budget_raised:
        _nb = int(state.get("tokens_budget") or 0)
        for _c in _ck:
            if isinstance(_c, dict):
                try:
                    if int(_c.get("tokens_budget") or 0) < _nb:
                        _c["tokens_budget"] = _nb
                except (TypeError, ValueError):
                    _c["tokens_budget"] = _nb

    try:
        store.update_run_phase(run_id, "executing")
    except Exception:
        _log.debug("update_run_phase executing failed on stage-operation", exc_info=True)
    try:
        store.update_tokens_budget(
            run_id,
            int(state.get("tokens_budget") or 0),
            tokens_used=int(state.get("tokens_used") or 0),
        )
    except Exception:
        _log.debug("update_tokens_budget on stage-operation failed", exc_info=True)

    _stages_raw = stages_raw or None
    _raised_budget = int(state.get("tokens_budget") or 0)

    async def _run_stage_operation():
        try:
            engine = _reconstruct_engine(
                project_id,
                run_id,
                store,
                _stages_raw,
                tokens_budget=_raised_budget,
            )
            if engine is None:
                raise RuntimeError("Failed to reconstruct pipeline engine")
            # 双写：state 与 engine 配置上限一致，避免 cost_fuse 读错边
            try:
                engine._config.max_tokens_per_run = _raised_budget
            except Exception:
                _log.debug("sync engine max_tokens_per_run skipped", exc_info=True)
            engine._state = dict(state)
            await engine.run(project_id, state)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            _log.error("Stage operation %s failed for %s: %s", op, project_id, str(e)[:500], exc_info=True)
            try:
                store.update_run_phase(run_id, "failed", str(e)[:500])
            except Exception:
                logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
            _emit_pipeline_session(
                session_id=str(project_id),
                run_id=str(run_id),
                event_type="pipeline_failed",
                payload={
                    "action": "stage_operation_failed",
                    "source": f"pipeline.stage_operation.{op}",
                    "error": str(e)[:500],
                },
            )

    _spawn_pipeline_task(project_id, _run_stage_operation())
    return {
        "status": "accepted",
        "run_id": run_id,
        "op": op,
        "target_idx": target_idx,
        "tokens_budget": _raised_budget,
        "tokens_used": int(state.get("tokens_used") or 0),
        "budget_auto_raised": _budget_raised,
        "tokens_budget_before": _budget_before,
    }


# ═══ v4.0: 跨会话 Pipeline 恢复 ═══

@router.post("/pipelines/runs/{run_id}/resume", response_model=Dict[str, Any])
async def resume_pipeline_run(run_id: str, body: dict = Body(default_factory=dict)):
    """Restart a failed/interrupted pipeline from its last completed stage.

    Args:
        run_id: 运行 ID。
        body: 请求体 dict。
    """
    from core.api.core_facade import get_pipeline_run_store

    store = get_pipeline_run_store()
    run = store.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

    session_id = body.get("session_id", run.get("project_id", ""))
    config_data = run.get("config", {})

    try:
        # Phase B：对外续跑走 resume_session（内部仍委托 resume_from_checkpoint）
        from core.harness.execution.session_events import (
            classify_session_stall,
            resume_session,
        )

        result = await resume_session(
            str(session_id or ""),
            run_id=run_id,
            config=config_data,
        )
        # B-Hard：resume 响应附带卡住域（llm/tool/policy），便于运维区分
        stall = classify_session_stall(
            str(session_id or ""), run_id=str(run_id or "")
        )
        ttft = {}
        try:
            from core.harness.execution.exec_adapter import session_ttft_markers

            ttft = session_ttft_markers(str(session_id or ""))
        except Exception:
            ttft = {}
        # 为什么：默认路径 — pipeline resume HTTP 面登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(session_id or run_id)
            note_external_resume(
                sid,
                source="pipeline.resume",
                run_id=str(run_id),
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on pipeline.resume",
                exc_info=True,
            )
        return {
            "status": "resumed",
            "run_id": run_id,
            "result": dict(result),
            "stall_domain": stall,
            "ttft_markers": ttft,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)[:200])
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


# ═══ 事件源纯度：Fork 会话 + 血缘查询 ═══

@router.post("/pipelines/runs/{run_id}/fork", response_model=Dict[str, Any])
async def fork_pipeline_run(run_id: str, body: dict = Body(default_factory=dict)):
    """Fork a new run from an existing run's append-only event log.

    Args:
        run_id: 运行 ID。
        body: 请求体 dict。
    """
    from core.api.core_facade import get_pipeline_run_store

    store = get_pipeline_run_store()
    new_run_id = str(body.get("new_run_id") or "").strip()
    if not new_run_id:
        raise HTTPException(status_code=400, detail="new_run_id is required")
    project_id = str(body.get("project_id") or "")
    note = str(body.get("note") or "")

    folded = store.fork_run_from_events(
        run_id, new_run_id, project_id=project_id, note=note)
    if folded is None:
        raise HTTPException(status_code=404,
                            detail=f"Source run has no event log to fork: {run_id}")

    # 为什么：默认路径 — pipeline fork 登记 Session（子 run 血缘）
    try:
        from core.api.core_facade import note_external_resume

        parent = store.get_run(run_id) or {}
        sid = str(project_id or parent.get("project_id") or "")
        note_external_resume(
            sid,
            source="pipelines.fork",
            run_id=str(new_run_id),
            extra={
                "parent_run_id": str(run_id),
                "note": str(note or ""),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on pipelines.fork",
            exc_info=True,
        )

    return {"status": "forked", "run_id": new_run_id,
            "parent_run_id": run_id, "fork_point": folded}


@router.get("/pipelines/runs/{run_id}/forks", response_model=Dict[str, Any])
async def list_pipeline_forks(run_id: str, limit: int = 50):
    """List run_ids forked from the given parent (fork lineage 血缘查询).

    Args:
        run_id: 运行 ID。
        limit: 返回条数上限。
    """
    from core.api.core_facade import get_pipeline_run_store

    store = get_pipeline_run_store()
    children = store.list_forked_runs(run_id, limit=int(limit))
    return {"parent_run_id": run_id, "forked_runs": children, "count": len(children)}
