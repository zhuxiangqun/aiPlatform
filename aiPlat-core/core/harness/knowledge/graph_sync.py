"""
GraphSyncHandler — keeps capability + code graphs in sync with resource mutations.

Subscribes to RESOURCE_MUTATED events via the Observability EventBus.
On receiving an event, clears both graph caches after a 2-second debounce,
so the next consumer call (overview, capability page, diagnostics) rebuilds naturally.
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Optional

_log = logging.getLogger(__name__)

_DEFAULT_GRAPH_TTL = 60.0


def graph_memory_ttl_seconds() -> float:
    """读路径内存 TTL（秒）：``AIPLAT_GRAPH_TTL``，默认 60。

    为什么：SQLite 命中后仍会 mtime/walk；TTL 内直接返回内存图，失效靠
    ``clear_*`` / GraphSync / TTL 到期。``<=0`` 关闭 early-hit（仍走 SQLite）。

    Returns:
        TTL 秒数；``<=0`` 表示禁用内存 early-hit。
    """
    raw = (os.getenv("AIPLAT_GRAPH_TTL") or "").strip()
    if not raw:
        return _DEFAULT_GRAPH_TTL
    try:
        return float(raw)
    except ValueError:
        return _DEFAULT_GRAPH_TTL


def graph_sync_enabled() -> bool:
    """Resource EventBus → 图谱失效是否启用（``AIPLAT_GRAPH_SYNC``）。

    为什么：改善方案要求每条 FIX 可单独回退；``0/false/off/no`` 跳过
    ``GraphSyncHandler.wire``，不订 ``RESOURCE_MUTATED``。

    Returns:
        默认 True；显式关闭时为 False。
    """
    raw = (os.getenv("AIPLAT_GRAPH_SYNC") or "1").strip().lower()
    return raw not in ("0", "false", "off", "no")


class GraphSyncHandler:
    """Centralized handler for resource mutation → graph cache invalidation."""

    def __init__(self):
        """初始化。
        """
        self._debounce_task: Optional[asyncio.Task] = None
        self._debounce_secs = 2.0

    async def on_resource_mutated(self, event):
        """Debounced cache clear: coalesces rapid mutations into one invalidation.

        Args:
            event: event 参数。
        """
        if self._debounce_task and not self._debounce_task.done():
            self._debounce_task.cancel()
        self._debounce_task = asyncio.create_task(self._clear_after_debounce())

    async def _clear_after_debounce(self):
        await asyncio.sleep(self._debounce_secs)
        try:
            from core.harness.knowledge.capability_graph import clear_capability_cache
            clear_capability_cache()
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        try:
            from core.harness.knowledge.code_graph import clear_cache
            clear_cache()
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        # 2026-08-25: ABox 缓存同步失效——wiki 变更时 GraphIndex（本体实例图）也需重建，
        # 避免 kb_graph（文档级三元组）与 GraphIndex（本体实例图）双图库查询不一致
        # （知识管理审计 Q3 收尾；语义边界不变：各自真相源，本步保证 ABox 缓存不陈旧）。
        try:
            from core.harness.knowledge.knowledge_abox_builder import invalidate_abox_cache
            invalidate_abox_cache()
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    @classmethod
    async def wire(cls):
        """Register handler on the Resource EventBus（observability.events）。

        与 observation.event_bus（per-run syscall 总线）同名不同物；须先
        ``await EventBus.get_instance().start()`` 才有 dispatch。
        ``AIPLAT_GRAPH_SYNC=0`` 时跳过订阅（可回退）。
        """
        if not graph_sync_enabled():
            _log.info("GraphSyncHandler skipped (AIPLAT_GRAPH_SYNC=0)")
            return
        try:
            from core.harness.observability.events import EventBus, EventType
            bus = EventBus.get_instance()
            handler = cls()
            bus.subscribe(EventType.RESOURCE_MUTATED, handler.on_resource_mutated)
            _log.info("GraphSyncHandler wired to Resource EventBus (observability.events)")
        except Exception:
            # 为什么：接线失败会导致图谱永不同步；须 warning 可见，勿降为 debug
            _log.warning("Resource EventBus unavailable; skipping GraphSyncHandler wire", exc_info=True)
