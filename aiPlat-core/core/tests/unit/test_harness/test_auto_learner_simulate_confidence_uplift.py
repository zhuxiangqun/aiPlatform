"""AutoLearner.simulate：高通过率抬升 confidence，使 process_pending(0.9) 可达。"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.harness.learning import AutoLearner, SkillDraft


def _draft(*, confidence: float = 0.8) -> SkillDraft:
    return SkillDraft(
        name="t-draft",
        display_name="t",
        category="self_learned",
        description="d",
        sop_body="## Rule\nstep",
        effects=[],
        source_run_id="r1",
        source_agent_id="a1",
        source_error="e",
        source_type="failure",
        confidence=confidence,
        max_edits=3,
        edit_count=1,
        created_at="2026-01-01T00:00:00Z",
    )


@pytest.mark.asyncio
async def test_simulate_uplifts_confidence_on_pass():
    learner = AutoLearner()
    draft = _draft(confidence=0.8)
    sim = MagicMock()
    sim.validate = AsyncMock(return_value=0.9)
    with patch("core.harness.learning.skill_simulator.SkillSimulator", return_value=sim):
        rate = await learner.simulate(draft)
    assert rate == 0.9
    assert draft.status == "pending_review"
    assert draft.confidence >= 0.9
    assert draft.simulation_pass_rate == 0.9


@pytest.mark.asyncio
async def test_simulate_does_not_approve():
    learner = AutoLearner()
    draft = _draft(confidence=0.85)
    learner.approve = AsyncMock(return_value=True)
    sim = MagicMock()
    sim.validate = AsyncMock(return_value=1.0)
    with patch("core.harness.learning.skill_simulator.SkillSimulator", return_value=sim):
        await learner.simulate(draft)
    learner.approve.assert_not_called()


@pytest.mark.asyncio
async def test_simulate_low_pass_rejects_without_uplift():
    learner = AutoLearner()
    draft = _draft(confidence=0.8)
    sim = MagicMock()
    sim.validate = AsyncMock(return_value=0.5)
    with patch("core.harness.learning.skill_simulator.SkillSimulator", return_value=sim):
        await learner.simulate(draft)
    assert draft.status == "rejected"
    assert draft.confidence == 0.8


@pytest.mark.asyncio
async def test_process_pending_can_auto_approve_after_uplift():
    learner = AutoLearner()
    draft = _draft(confidence=0.8)
    sim = MagicMock()
    sim.validate = AsyncMock(return_value=0.9)
    with patch("core.harness.learning.skill_simulator.SkillSimulator", return_value=sim):
        await learner.simulate(draft)
    learner._storage[draft.name] = draft
    with patch.object(learner, "approve", new=AsyncMock(return_value=True)) as appr:
        with patch("core.harness.security.code_auditor.CodeAuditor") as Aud:
            Aud.return_value.audit.return_value = MagicMock(high_count=0)
            out = await learner.process_pending(min_confidence=0.9)
    assert out.get("auto_approved", 0) >= 1
    appr.assert_awaited()
