"""Q4 multi-worker-min：同机双 worker_id + file lease + cattle resume。

非目标：不启真实多进程；不连 Redis；不宣称 Q4 达标。
金路径：w1 持锁写进度 → w2 resume 冲突 → w1「死」释放 → w2 仅 session_id 续跑；事件完整。
"""

from __future__ import annotations

import os
from typing import Any, Dict
from unittest.mock import AsyncMock

import pytest


def _reset(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.delenv("AIPLAT_SESSION_LEASE_BACKEND", raising=False)
    import core.harness.execution.pipeline_run_store as prs
    import core.harness.execution.session_lease as sl

    prs._store = None
    # 清掉可能残留的 redis 客户端单例
    if hasattr(sl, "_redis_client"):
        sl._redis_client = None  # type: ignore[attr-defined]
    return prs.get_pipeline_run_store()


@pytest.mark.asyncio
async def test_q4_multi_worker_min_conflict_then_cattle_resume(tmp_path, monkeypatch):
    """双 worker：冲突防双写；释放后第二 worker 仅凭 session_id 续跑且日志完整。"""
    store = _reset(tmp_path, monkeypatch)
    session_id = "sess_q4_mw"
    run_id = "run_q4_mw"
    store.create_run(run_id, session_id, total_stages=2)
    store.upsert_stage(run_id, "s0", stage_idx=0, status="completed")
    store.upsert_stage(run_id, "s1", stage_idx=1, status="pending")
    store.update_run_phase(run_id, "failed", error="worker1 rolling")

    from core.harness.execution.session_events import (
        emit_session_event,
        get_events,
        resume_session,
    )
    from core.harness.execution.session_lease import (
        SessionWriterConflict,
        acquire_session_writer,
        release_session_writer,
        session_writer_holder,
    )

    # —— worker-1 获锁并写进度 ——
    lease1 = acquire_session_writer(session_id, worker_id="worker-1", ttl_s=60)
    assert lease1["worker_id"] == "worker-1"
    assert session_writer_holder(session_id)["worker_id"] == "worker-1"

    emit_session_event(
        session_id=session_id,
        run_id=run_id,
        event_type="pipeline_progress",
        stage_id="s0",
        payload={"phase": "executing", "current_stage_idx": 0, "worker": "worker-1"},
    )
    emit_session_event(
        session_id=session_id,
        run_id=run_id,
        event_type="pipeline_failed",
        stage_id="s1",
        payload={
            "phase": "failed",
            "current_stage_idx": 1,
            "error": "worker1 rolling",
            "stall_domain": "llm",
        },
    )
    before = get_events(session_id, offset=0, limit=50)
    assert len(before) >= 2
    before_seqs = [e.seq for e in before]

    # —— worker-2 在 w1 存活时不得 resume（防双活写）——
    with pytest.raises(SessionWriterConflict):
        await resume_session(session_id, worker_id="worker-2")

    # 冲突后事件不得被第二 writer 污染
    mid = get_events(session_id, offset=0, limit=50)
    assert [e.seq for e in mid] == before_seqs

    # —— worker-1「死」：释放租约（模拟滚动下线）——
    assert release_session_writer(session_id, worker_id="worker-1") is True
    assert session_writer_holder(session_id) is None

    captured: Dict[str, Any] = {}

    class _Worker2Engine:
        async def resume_from_checkpoint(self, rid: str, sid: str = ""):
            captured["run_id"] = rid
            captured["session_id"] = sid
            return {
                "phase": "done",
                "_q4_mw": True,
                "session_id": sid,
                "run_id": rid,
            }

    monkeypatch.setattr(
        "core.api.core_facade.create_pipeline_engine",
        lambda config=None: _Worker2Engine(),
    )

    out = await resume_session(session_id, worker_id="worker-2", config={})
    assert out.get("_q4_mw") is True
    assert captured["session_id"] == session_id
    assert captured["run_id"] == run_id

    # resume 结束后租约应释放，事件仍完整
    assert session_writer_holder(session_id) is None
    after = get_events(session_id, offset=0, limit=50)
    assert len(after) >= len(before)
    assert before_seqs == [e.seq for e in after[: len(before_seqs)]]


@pytest.mark.asyncio
async def test_q4_multi_worker_min_expired_lease_allows_failover(tmp_path, monkeypatch):
    """w1 租约过期后 w2 可偷锁并 resume（同机 failover 最小面）。"""
    store = _reset(tmp_path, monkeypatch)
    session_id = "sess_q4_expire"
    run_id = "run_q4_expire"
    store.create_run(run_id, session_id, total_stages=1)

    import time

    from core.harness.execution import session_lease as sl
    from core.harness.execution.session_events import resume_session
    from core.harness.execution.session_lease import (
        acquire_session_writer,
        release_session_writer,
    )

    acquire_session_writer(session_id, worker_id="worker-old", ttl_s=5)
    path = sl._lease_path(session_id)
    data = sl._read(path)
    assert data
    data["expires_at"] = time.time() - 1
    sl._write(path, data)

    monkeypatch.setattr(
        "core.api.core_facade.create_pipeline_engine",
        lambda config=None: type(
            "E",
            (),
            {
                "resume_from_checkpoint": AsyncMock(
                    return_value={"ok": True, "_failover": True}
                )
            },
        )(),
    )

    out = await resume_session(session_id, worker_id="worker-new", config={})
    assert out.get("_failover") is True
    release_session_writer(session_id, worker_id="worker-new")
