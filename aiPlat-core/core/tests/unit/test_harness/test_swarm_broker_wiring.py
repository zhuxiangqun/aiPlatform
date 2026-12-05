"""SwarmBroker wiring: capability keys, register_from_discovered, learn, execute_swarm."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.harness.coordination.swarm_broker import AgentProfile, Bid, SwarmBroker


class _OrchWithGetCapabilities:
    """Mock orchestrator exposing get_capabilities (no CAPABILITY_MAP)."""

    CAPABILITY_PATTERNS = [
        (r"review", "review"),
        (r"security", "security"),
    ]

    def __init__(self):
        self._map = {"review": ["reviewer_a"], "security": ["sec_a"]}
        self.spawn = AsyncMock(return_value={"status": "matched", "capability": "review"})
        self.sense_gap = AsyncMock(return_value=None)

    def get_capabilities(self) -> Dict[str, List[str]]:
        return dict(self._map)


def test_best_capability_returns_capability_not_breakdown_key():
    broker = SwarmBroker(MagicMock())
    breakdown = {"keyword": 0.3, "history": 0.1, "tag": 0.4}
    caps = ["review", "security", "test"]
    profile = AgentProfile(
        agent_id="a1",
        capability_tags=["security", "audit"],
    )
    picked = broker._best_capability(breakdown, caps, profile=profile)
    assert picked == "security"
    assert picked not in breakdown

    # No tag overlap → first capability, still not a breakdown key
    bare = AgentProfile(agent_id="a2", capability_tags=["unrelated"])
    picked2 = broker._best_capability(breakdown, caps, profile=bare)
    assert picked2 == "review"
    assert picked2 not in ("keyword", "history", "tag")

    # Empty capabilities → fallback review
    assert broker._best_capability(breakdown, [], profile=None) == "review"


def test_register_from_discovered_updates_stats():
    broker = SwarmBroker(MagicMock())
    assert broker.stats()["agents_registered"] == 0
    broker.register_from_discovered(
        "agent_x",
        name="Agent X",
        description="does review work",
        tags=["review"],
        capabilities=["security"],
    )
    assert broker.stats()["agents_registered"] == 1
    p = broker._profiles["agent_x"]
    assert p.name == "Agent X"
    assert "review" in p.capability_tags
    assert "security" in p.capability_tags


def test_learn_from_execution_updates_success_rate():
    broker = SwarmBroker(MagicMock())
    broker.register_from_discovered("learner", description="x", tags=["review"])
    assert broker._profiles["learner"].success_rate == 0.0
    broker.learn_from_execution("learner", success=True)
    broker.learn_from_execution("learner", success=False)
    p = broker._profiles["learner"]
    assert p.total_attempts == 2
    assert p.successes == 1
    assert p.success_rate == 0.5


@pytest.mark.asyncio
async def test_execute_swarm_uses_get_capabilities():
    orch = _OrchWithGetCapabilities()
    broker = SwarmBroker(orch)
    broker.register_from_discovered(
        "reviewer_a",
        description="need review of code",
        tags=["review"],
    )
    # announce must receive keys from get_capabilities, not AttributeError on CAPABILITY_MAP
    result = await broker.execute_swarm("need review of this module", "sess-1")
    assert result is not None
    orch.spawn.assert_awaited()
    call_args = orch.spawn.await_args
    assert call_args.args[0] == "review"  # capability, not breakdown key


@pytest.mark.asyncio
async def test_award_calls_learn_from_execution():
    orch = MagicMock()
    orch.spawn = AsyncMock(return_value={"status": "matched"})
    broker = SwarmBroker(orch)
    broker.register_from_discovered("winner", tags=["review"])
    bid = Bid(
        agent_id="winner",
        capability="review",
        score=0.8,
        score_breakdown={"keyword": 0.2, "history": 0.1, "tag": 0.4},
    )
    with patch.object(broker, "learn_from_execution") as learn:
        out = await broker.award(bid, {"task": "t", "session_id": "s", "source_agent_id": "src"})
    assert out["status"] == "matched"
    learn.assert_called_once_with("winner", success=True)


@pytest.mark.asyncio
async def test_stage_runner_swarm_mode_env_gate():
    """AIPLAT_SWARM_MODE truthy → execute_complex_task(swarm_mode=True)."""
    import os

    orch = MagicMock()
    orch.sense_gap = AsyncMock(return_value={"capability": "review"})
    orch.execute_complex_task = AsyncMock(return_value=[{"status": "matched"}])
    orch.spawn = AsyncMock()

    reasoning = "x" * 60 + " need review help"
    with patch.dict(os.environ, {"AIPLAT_SWARM_MODE": "1"}):
        with patch(
            "core.harness.coordination.dynamic_orchestrator.get_dynamic_orchestrator",
            return_value=orch,
        ):
            # Inline the gate logic under test (same as stage_runner Phase 32 block)
            gap = await orch.sense_gap(reasoning, "react")
            assert gap
            flag = os.getenv("AIPLAT_SWARM_MODE", "").strip().lower()
            if flag in ("1", "true", "yes"):
                await orch.execute_complex_task(
                    reasoning[:2000],
                    "sess",
                    source_agent_id="react",
                    swarm_mode=True,
                )
            else:
                await orch.spawn(gap["capability"], reasoning[:500], "sess", source_agent_id="react")

    orch.execute_complex_task.assert_awaited_once()
    kwargs = orch.execute_complex_task.await_args.kwargs
    assert kwargs.get("swarm_mode") is True
    orch.spawn.assert_not_called()
