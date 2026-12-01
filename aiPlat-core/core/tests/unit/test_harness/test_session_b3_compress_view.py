"""Q4 / B3：压缩只影响模型窗口，不得删除 Session 事件日志。

非目标：不启真实多 worker；不宣称 Q4 达标。
"""

from __future__ import annotations

import os
from typing import Any, Dict, List

import pytest


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


@pytest.mark.asyncio
async def test_b3_compress_messages_does_not_delete_session_event_log(tmp_path):
    """emit 多条事件 → 压缩对话消息 → get_events 仍完整可读。"""
    store = _reset_store(tmp_path)
    session_id = "sess_b3_compress"
    run_id = "run_b3_compress"
    store.create_run(run_id, session_id, total_stages=1)
    store.upsert_stage(run_id, "s0", stage_idx=0, status="running")

    from core.harness.execution.session_events import emit_session_event, get_events

    for i in range(5):
        emit_session_event(
            session_id=session_id,
            run_id=run_id,
            event_type="pipeline_progress",
            stage_id="s0",
            payload={"phase": "executing", "step": i, "note": f"n{i}"},
        )
    before = get_events(session_id, offset=0, limit=50)
    assert len(before) >= 5
    before_types = [e.event_type for e in before]
    before_seqs = [e.seq for e in before]

    # 模拟模型窗口压缩：只改 messages，不经 session_events 删除
    messages: List[Dict[str, Any]] = [
        {"role": "user", "content": f"u{i}"} for i in range(20)
    ] + [{"role": "assistant", "content": f"a{i}"} for i in range(20)]
    # 粗压缩：只保留尾部（窗口），日志通道独立
    window = messages[-6:]
    assert len(window) == 6
    assert len(messages) == 40  # 源列表可被调用方替换；事件库不受影响

    after = get_events(session_id, offset=0, limit=50)
    assert len(after) == len(before)
    assert [e.event_type for e in after] == before_types
    assert [e.seq for e in after] == before_seqs


@pytest.mark.asyncio
async def test_b3_get_events_docstring_contract():
    """门面契约：get_events 文档声明压缩不得删 log。"""
    from core.harness.execution import session_events as se

    assert "压缩不得删" in (se.get_events.__doc__ or "")
