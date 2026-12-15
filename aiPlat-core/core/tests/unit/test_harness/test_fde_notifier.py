"""fde_notifier：无 webhook 配置时不得留下未 await 协程。"""
from __future__ import annotations

import pytest

from core.harness.infrastructure.gateway.fde_notifier import _notify_safe, notify


def test_notify_noop_without_configured_channels(monkeypatch):
    monkeypatch.setenv("AIPLAT_FDE_NOTIFY_ENABLED", "true")

    class _EmptyGw:
        def get_configured_channels(self):
            return []

    monkeypatch.setattr(
        "core.harness.infrastructure.gateway.messaging.MessagingGateway",
        _EmptyGw,
    )
    # 不应抛错；也不应留下未 await 协程
    notify("验收检查完成", "demo-domain", {"passed": True})
    _notify_safe("验收检查完成", "demo-domain", {"passed": True})


@pytest.mark.asyncio
async def test_notify_safe_inside_running_loop_no_warn(monkeypatch, recwarn):
    monkeypatch.setenv("AIPLAT_FDE_NOTIFY_ENABLED", "true")

    class _EmptyGw:
        def get_configured_channels(self):
            return []

    monkeypatch.setattr(
        "core.harness.infrastructure.gateway.messaging.MessagingGateway",
        _EmptyGw,
    )
    _notify_safe("灰度质量门禁", "demo", {"score": 1})
    # RuntimeWarning: coroutine was never awaited 不得再出现
    assert not any(issubclass(w.category, RuntimeWarning) for w in recwarn.list)
