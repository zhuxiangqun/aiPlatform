"""顾问热路径 ContextBus 薄入口（委托 OS 信封，禁平行组装栈）。

非目标：不在应用层再实现 assemble_agent_context；不注入 Episodic。
入口：``build_consultant_domain_block`` → ``build_context_bus_overlay``。
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def build_consultant_domain_block(
    *,
    tenant_id: str = "",
    route: str = "",
) -> str:
    """委托 OS Envelope ContextBus overlay（与 sys_llm_generate 同一栈）。

    Args:
        tenant_id: 租户（注入参数透传）。
        route: 当前路由（可选；供术语层作 hint）。

    Returns:
        已标注的域参考文本；失败或空则空串。
    """
    try:
        from core.harness.assembly.envelope import build_context_bus_overlay
    except Exception:
        logger.debug("OS envelope ContextBus import failed", exc_info=True)
        return ""

    try:
        overlay, _ = build_context_bus_overlay(
            tenant_id=tenant_id or "",
            route=route or "",
        )
        return overlay or ""
    except Exception:
        logger.debug("build_context_bus_overlay failed", exc_info=True)
        return ""
