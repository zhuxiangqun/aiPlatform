"""DynamicOrchestrator capability map seeding + preferred spawn."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.harness.coordination.dynamic_orchestrator import DynamicOrchestrator
from core.harness.coordination.swarm_broker import Bid, SwarmBroker


def test_seed_intersects_allowlist_only(monkeypatch):
    monkeypatch.delenv("AIPLAT_ROLE_AGENT_MAP", raising=False)
    orch = DynamicOrchestrator()
    out = orch.seed_from_discovered(
        [
            ("reviewer_a", ["review", "phase_b"], ["security"]),
            ("noise_agent", ["phase_b", "custom_only"], []),
            ("tester_b", [], ["test"]),
        ]
    )
    assert "phase_b" not in out
    assert "custom_only" not in out
    assert out.get("review") == ["reviewer_a"]
    assert out.get("security") == ["reviewer_a"]
    assert out.get("test") == ["tester_b"]
    # noise_agent had empty allowlist intersection → not registered under any key
    for agents in out.values():
        assert "noise_agent" not in agents


def test_seed_skipped_when_env_map_set(monkeypatch):
    monkeypatch.setenv(
        "AIPLAT_ROLE_AGENT_MAP",
        '{"review": ["env_reviewer"]}',
    )
    orch = DynamicOrchestrator()
    assert orch.get_capabilities() == {"review": ["env_reviewer"]}
    before = dict(orch.get_capabilities())
    out = orch.seed_from_discovered(
        [("discovered_reviewer", ["review"], [])]
    )
    assert out == before
    assert orch.get_capabilities() == before
    assert "discovered_reviewer" not in (orch.get_capabilities().get("review") or [])


@pytest.mark.asyncio
async def test_spawn_prefers_awarded_agent(monkeypatch):
    monkeypatch.delenv("AIPLAT_ROLE_AGENT_MAP", raising=False)
    orch = DynamicOrchestrator()
    orch.register_capability_agents("review", ["first_agent", "awarded_agent"])

    mock_coord = MagicMock()
    mock_coord.execute_single = AsyncMock(
        return_value=MagicMock(output="ok review")
    )

    with patch(
        "core.harness.integration.get_subagent_coordinator",
        return_value=mock_coord,
    ):
        result = await orch.spawn(
            "review",
            "need review",
            "sess-1",
            preferred_agent_id="awarded_agent",
        )

    assert result is not None
    assert result.get("target_agent") == "awarded_agent"
    mock_coord.execute_single.assert_awaited_once()
    assert mock_coord.execute_single.await_args.kwargs["subagent_name"] == "awarded_agent"


@pytest.mark.asyncio
async def test_award_passes_preferred_agent_id():
    orch = MagicMock()
    orch.spawn = AsyncMock(return_value={"status": "matched"})
    broker = SwarmBroker(orch)
    bid = Bid(
        agent_id="winner",
        capability="review",
        score=0.9,
        score_breakdown={"keyword": 0.2, "history": 0.1, "tag": 0.4},
    )
    await broker.award(
        bid,
        {"task": "t", "session_id": "s", "source_agent_id": "src"},
    )
    orch.spawn.assert_awaited_once()
    kwargs = orch.spawn.await_args.kwargs
    assert kwargs.get("preferred_agent_id") == "winner"
