"""FDE Event Notifier — 推送交付事件到企业消息通道 (v2.8)."""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any, Dict, Optional

logger = logging.getLogger("fde_notifier")

_NOTIFY_ENABLED = os.getenv("AIPLAT_FDE_NOTIFY_ENABLED", "true").lower() == "true"
_DEFAULT_CHANNELS = os.getenv("AIPLAT_FDE_NOTIFY_CHANNELS", "feishu,wecom,slack")


def notify(
    event_type: str,
    domain_id: str,
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    """将 FDE 事件推到已配置的企业消息通道（同步入口，内部调度 async）。

    Args:
        event_type: 事件类型短名（如「验收检查完成」）。
        domain_id: 业务域 id。
        detail: 附加字段；会压成 GatewayMessage.fields。
    """
    if not _NOTIFY_ENABLED:
        return

    channels = [c.strip() for c in _DEFAULT_CHANNELS.split(",") if c.strip()]
    if not channels:
        return

    try:
        from core.harness.infrastructure.gateway.messaging import (
            GatewayChannel,
            GatewayMessage,
            MessageLevel,
            MessagingGateway,
        )

        gw = MessagingGateway()
        # 为什么：无适配器配置时直接返回，避免构造未 await 的 send 协程（单测/本地零 webhook）
        if not gw.get_configured_channels():
            return

        detail = detail or {}
        fields = {"domain": str(domain_id or "")}
        for k, v in detail.items():
            fields[str(k)] = str(v)
        msg = GatewayMessage(
            title=f"[FDE] {event_type}",
            content=str(detail.get("summary") or event_type),
            level=MessageLevel.INFO,
            fields=fields,
        )

        async def _send_all() -> None:
            for name in channels:
                try:
                    ch = GatewayChannel(name)
                except ValueError:
                    continue
                if ch.value not in gw.get_configured_channels():
                    continue
                await gw.send(msg, channel=ch)

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop is not None and loop.is_running():
            # 为什么：技能/SLA 同步路径不能 await；挂到当前 loop，禁止丢弃裸协程
            loop.create_task(_send_all())
        else:
            asyncio.run(_send_all())
    except ImportError:
        logger.debug("MessagingGateway not available, skipping FDE notification")
    except Exception as e:
        logger.debug("FDE notification failed: %s", e)


def _notify_safe(
    event_type: str,
    domain_id: str,
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    """Safe wrapper — never raises.

    Args:
        event_type: 事件类型短名。
        domain_id: 业务域 id。
        detail: 附加字段。
    """
    try:
        notify(event_type, domain_id, detail)
    except Exception:
        logging.getLogger(__name__).debug("_notify_safe failed", exc_info=True)
