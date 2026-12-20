"""强制重建须 cancel 后台 Task，不能只改 DB phase。"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "aiPlat-core"))

from core.api.routers import pipeline_execution as pe  # noqa: E402


def test_stop_in_memory_cancels_tracked_task():
    """登记中的后台任务必须被 cancel，而不是留给 skill 跑完。"""

    async def _inner() -> None:
        started = asyncio.Event()
        cancelled = asyncio.Event()

        async def hang() -> None:
            started.set()
            try:
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                cancelled.set()
                raise

        task = asyncio.create_task(hang())
        pe._running_tasks["prj_stop_test"] = task
        await started.wait()
        with patch("core.api.core_facade.get_running_pipeline", return_value=None):
            stopped = await pe._stop_in_memory_engine("prj_stop_test")
        assert stopped is True
        assert cancelled.is_set()
        assert task.done()
        assert pe._running_tasks.get("prj_stop_test") is None

    asyncio.run(_inner())
