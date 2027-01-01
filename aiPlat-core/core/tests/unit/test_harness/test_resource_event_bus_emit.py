"""FIX-01：Resource EventBus 在无 running loop 时可同步入队。"""

from __future__ import annotations

import asyncio
import threading

import pytest

from core.harness.observability.events import EventBus, EventType


def test_emit_from_thread_without_loop_enqueues():
    """模拟 manager 线程池：无 running loop 时 emit 须同步入队。"""
    bus = EventBus()
    err: list[BaseException] = []

    def _worker():
        try:
            bus.emit(
                EventType.RESOURCE_MUTATED,
                source="test",
                data={"ok": True},
            )
        except BaseException as e:  # noqa: BLE001 — 测试收集任意失败
            err.append(e)

    t = threading.Thread(target=_worker)
    t.start()
    t.join(timeout=2)
    assert not err, err
    assert bus.get_queue_size() >= 1


@pytest.mark.asyncio
async def test_sync_enqueued_event_is_dispatched():
    """start 后应消费同步入队的 RESOURCE_MUTATED。"""
    bus = EventBus()
    bus.emit(EventType.RESOURCE_MUTATED, source="test", data={"ok": True})
    # 上面若在 async 测试里走 create_task，短暂等待入队
    await asyncio.sleep(0)
    if bus.get_queue_size() < 1:
        # 强制再走一次同步路径：在线程里 emit
        def _worker():
            bus.emit(EventType.RESOURCE_MUTATED, source="test", data={"ok": True})

        t = threading.Thread(target=_worker)
        t.start()
        t.join(timeout=2)

    received = []

    async def _handler(event):
        received.append(event)

    bus.subscribe(EventType.RESOURCE_MUTATED, _handler)
    await bus.start()
    try:
        for _ in range(40):
            if received:
                break
            await asyncio.sleep(0.05)
        assert received, "dispatcher should consume enqueued event"
        assert received[0].data.get("ok") is True
    finally:
        await bus.stop()
