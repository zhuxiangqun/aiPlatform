"""
Arena wiring — manual-trigger endpoints for Darwin Arena (Elo competition).

Wires the previously-unwired arena subsystem (P0-B3): manual trigger only,
per arena's documented design (no background scheduling to control LLM costs).
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body

from core.api.core_facade import (arena_leaderboard, arena_run_round_robin,
                                  wake_agent_start, wake_agent_status,
                                  wake_agent_stop)

router = APIRouter(tags=["arena"])


@router.get("/arena/leaderboard")
async def get_arena_leaderboard() -> Dict[str, Any]:
    """Get Darwin Arena Elo leaderboard (empty before first run)."""
    return {"leaderboard": arena_leaderboard()}


@router.post("/arena/run")
async def run_arena(payload: dict = Body(...)) -> Dict[str, Any]:
    """Manually trigger a round-robin tournament.

    Args:
        payload: 载荷 dict。
    """
    contenders_raw = payload.get("contenders", [])
    contenders = [(str(c.get("name", "")), str(c.get("fn", "")))
                  for c in contenders_raw if isinstance(c, dict)]
    if not contenders:
        return {"error": "contenders required (list of {name, fn})"}
    result = await arena_run_round_robin(
        contenders=contenders,
        matches_per_pair=int(payload.get("matches_per_pair", 3)),
    )
    from core.api.core_facade import attach_eval_protocol, eval_protocol_from_generic

    out = dict(result) if isinstance(result, dict) else {"result": result}
    attached = attach_eval_protocol(
        out,
        eval_protocol_from_generic(
            task_id="arena:round-robin",
            target_kind="agent",
            target_ref="darwin-arena",
            result=out,
            suite="arena",
        ),
    )
    # 为什么：默认路径 — arena run 登记 Session
    try:
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        sid = str(payload.get("session_id") or f"arena-{_uuid.uuid4().hex[:12]}")
        note_external_resume(
            sid,
            source="eval.arena.run",
            extra={"contenders": len(contenders)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.arena.run",
            exc_info=True,
        )
    return attached


# ═══════════════════════════════════════════════════════════
# WakeAgent — zero-token filesystem change monitor
# ═══════════════════════════════════════════════════════════

@router.get("/wake-agent/status")
async def get_wake_agent_status() -> Dict[str, Any]:
    """Get WakeAgent filesystem-change monitor status."""
    return {"status": wake_agent_status()}


@router.post("/wake-agent/start")
async def start_wake_agent(payload: dict = Body(...)) -> Dict[str, Any]:
    """Start WakeAgent watching (zero-token checksum polling).

    Args:
        payload: 载荷 dict。
    """
    out = {"status": await wake_agent_start(paths=payload.get("paths"))}
    # 为什么：默认路径 — wake agent start 登记 Session
    try:
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        sid = str(payload.get("session_id") or f"wake-{_uuid.uuid4().hex[:12]}")
        note_external_resume(
            sid,
            source="eval.wake_agent.start",
            extra={"status": str(out.get("status") or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.wake_agent.start",
            exc_info=True,
        )
    return out


@router.post("/wake-agent/stop")
async def stop_wake_agent() -> Dict[str, Any]:
    """Stop WakeAgent."""
    status = await wake_agent_stop()
    # 为什么：默认路径 — wake-agent stop 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = "wake-agent-stop"
        note_external_resume(
            sid,
            source="eval.wake_agent.stop",
            run_id=sid,
            extra={"status": str(status)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.wake_agent.stop",
            exc_info=True,
        )
    return {"status": status}
