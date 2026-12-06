"""
Phase 37: SwarmBroker — Contract Net Protocol for emergent swarm collaboration.

Closes E-axis L5 gap: replaces regex-based agent lookup with a full
Contract Net Protocol (announce → bid → award), enabling agents to
self-evaluate their capabilities and compete for tasks autonomously.

Protocol:
  Announce: broadcast task to all registered agents
  Bid:     each agent self-evaluates (keyword 0.3 + history 0.3 + tag 0.4)
  Award:   select highest-scoring bid → execute task via sub-agent
  Fallback: if no bids, route through DynamicOrchestrator (Phase 32)

Key design decisions:
  - Cold-start exploration bonus: 0.1 for untested agents
  - No-bid fallback to DynamicOrchestrator (ensures task never orphaned)
  - Bid decision logged for audit (score breakdown per agent)
  - Agent profiles built from AGENT.md metadata + historical success rates

Honesty: profiles and bid history are in-memory only for this process;
no durable store and no fake success reporting.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("aiplat.swarm_broker")


@dataclass
class AgentProfile:
    """An agent's capability profile for self-evaluation."""

    agent_id: str
    name: str = ""
    description: str = ""
    capability_tags: List[str] = field(default_factory=list)
    total_attempts: int = 0
    successes: int = 0

    @property
    def success_rate(self) -> float:
        """Historical success fraction in [0, 1]; 0.0 when never attempted.

        Returns:
            successes / total_attempts, or 0.0 if total_attempts is 0.
        """
        return self.successes / self.total_attempts if self.total_attempts > 0 else 0.0

    def estimate_eta(self, task: str) -> str:
        """Rough ETA band from task length (word count heuristic).

        Args:
            task: Task text used only for length estimation.
        """
        l = len(task.split())
        if l < 20:
            return "5-10s"
        elif l < 100:
            return "10-30s"
        return "30s+"


@dataclass
class Bid:
    """A bid from an agent for a task."""

    agent_id: str
    capability: str
    score: float
    score_breakdown: Dict[str, float]  # keyword, history, tag
    eta: str = ""
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize bid for audit / stats.

        Returns:
            Plain dict with rounded score and breakdown.
        """
        return {
            "agent_id": self.agent_id,
            "capability": self.capability,
            "score": round(self.score, 3),
            "score_breakdown": self.score_breakdown,
            "eta": self.eta,
            "timestamp": self.timestamp,
        }


class SwarmBroker:
    """Contract Net Protocol broker for emergent swarm collaboration.

    In-memory only: registered profiles and bid history do not persist across
    process restarts. Outcomes come from real orchestrator.spawn results.

    Usage:
        broker = SwarmBroker(orchestrator)
        broker.register_agent("security_reviewer", AgentProfile(...))
        result = await broker.execute_swarm("security review code", session_id)
    """

    MIN_BID_SCORE = 0.3  # minimum score to submit a bid
    COLD_START_BONUS = 0.1  # exploration bonus for untested agents

    def __init__(self, orchestrator):
        """Bind an orchestrator used for spawn / capability discovery.

        Args:
            orchestrator: DynamicOrchestrator (or compatible) with spawn /
                sense_gap and optionally get_capabilities / CAPABILITY_MAP /
                CAPABILITY_PATTERNS.
        """
        self._orchestrator = orchestrator
        self._profiles: Dict[str, AgentProfile] = {}
        self._bid_history: List[Dict[str, Any]] = []
        self._total_swarms = 0

    def register_agent(self, agent_id: str, profile: AgentProfile) -> None:
        """Register or replace an agent profile for bidding.

        Args:
            agent_id: Stable agent identifier (key in ``_profiles``).
            profile: Capability / history profile used during announce.
        """
        self._profiles[agent_id] = profile

    def register_from_discovered(
        self,
        agent_id: str,
        *,
        name: str = "",
        description: str = "",
        tags: Optional[List[str]] = None,
        capabilities: Optional[List[str]] = None,
    ) -> None:
        """Build an ``AgentProfile`` from discovery metadata and register it.

        In-memory only; does not invent success history. Tags and capabilities
        are merged into ``capability_tags`` for bid scoring.

        Args:
            agent_id: Discovered agent id / directory name.
            name: Display name (falls back to agent_id).
            description: Free-text description for keyword overlap.
            tags: Optional tag list from DiscoveredAgent.
            capabilities: Optional capability list from DiscoveredAgent.
        """
        tag_set: List[str] = []
        for src in (tags or [], capabilities or []):
            for item in src:
                s = str(item).strip()
                if s and s not in tag_set:
                    tag_set.append(s)
        profile = AgentProfile(
            agent_id=agent_id,
            name=name or agent_id,
            description=description or "",
            capability_tags=tag_set,
        )
        self.register_agent(agent_id, profile)

    def learn_from_execution(self, agent_id: str, success: bool) -> None:
        """Update attempt / success counters after a real spawn outcome.

        No-op if ``agent_id`` is not registered. Does not invent success.

        Args:
            agent_id: Agent that was awarded / spawned.
            success: True when spawn reported status ``matched``.
        """
        if agent_id in self._profiles:
            p = self._profiles[agent_id]
            p.total_attempts += 1
            if success:
                p.successes += 1

    async def announce(self, task: str, capabilities: List[str]) -> List[Bid]:
        """Broadcast task and collect bids from all registered agents.

        Args:
            task: Task text to evaluate against each profile.
            capabilities: Real capability names (not score-breakdown keys)
                used for tag matching and Bid.capability selection.

        Returns:
            Bids sorted by score descending; empty when task is empty or
            no agent meets ``MIN_BID_SCORE``.
        """
        if not task:
            return []

        bids = []
        for agent_id, profile in self._profiles.items():
            score, breakdown = self._evaluate(profile, task, capabilities)
            if score >= self.MIN_BID_SCORE:
                bids.append(Bid(
                    agent_id=agent_id,
                    capability=self._best_capability(breakdown, capabilities, profile=profile),
                    score=score,
                    score_breakdown=breakdown,
                    eta=profile.estimate_eta(task),
                ))

        # Sort by score descending
        bids.sort(key=lambda b: -b.score)

        if bids:
            logger.info(
                "[swarm] announce: %d bids for task (top: %s %.3f)",
                len(bids), bids[0].agent_id, bids[0].score,
            )

        return bids

    def _evaluate(
        self, profile: AgentProfile, task: str, capabilities: List[str]
    ) -> Tuple[float, Dict[str, float]]:
        """Self-evaluate agent capability for a task.

        Scoring: keyword overlap 0.3 + history success rate 0.3 + tag match 0.4
        Cold-start: untested agents get a 0.1 exploration bonus.

        Args:
            profile: Agent under evaluation.
            task: Task text.
            capabilities: Capability names available for this announce.

        Returns:
            (total_score, breakdown) where breakdown keys are score components
            (keyword/history/tag), not capability names.
        """
        task_lower = task.lower()
        desc_lower = profile.description.lower()

        # Keyword overlap (0.3)
        task_words = set(task_lower.split())
        desc_words = set(desc_lower.split())
        if not task_words:
            kw_score = 0.0
        else:
            overlap = len(task_words & desc_words)
            kw_score = min(1.0, overlap / len(task_words)) * 0.3

        # Historical success rate (0.3) — cold start bonus
        if profile.total_attempts == 0:
            hist_score = self.COLD_START_BONUS
        else:
            hist_score = profile.success_rate * 0.3

        # Capability tag match (0.4)
        tag_score = 0.0
        if capabilities and profile.capability_tags:
            matches = set(capabilities) & set(profile.capability_tags)
            tag_score = (len(matches) / len(capabilities)) * 0.4 if capabilities else 0.2

        return kw_score + hist_score + tag_score, {
            "keyword": round(kw_score, 3),
            "history": round(hist_score, 3),
            "tag": round(tag_score, 3),
        }

    def _best_capability(
        self,
        breakdown: Dict[str, float],
        capabilities: List[str],
        profile: Optional[AgentProfile] = None,
    ) -> str:
        """Return a real capability from ``capabilities``, never breakdown keys.

        Prefer the first capability that intersects ``profile.capability_tags``.
        ``breakdown`` is retained for call-site compatibility; selection does
        not use score-component keys (keyword/history/tag).

        Args:
            breakdown: Score component map (unused for selection).
            capabilities: Allowed capability names for this announce.
            profile: Optional profile whose tags bias the pick.

        Returns:
            A capability string from ``capabilities``, or ``\"review\"`` if empty.
        """
        _ = breakdown  # retained for API compatibility; not used for key selection
        if not capabilities:
            return "review"
        if profile and profile.capability_tags:
            tags = set(profile.capability_tags)
            for cap in capabilities:
                if cap in tags:
                    return cap
        return capabilities[0]

    def _mapped_agent_for_capability(self, capability: str) -> Optional[str]:
        """Resolve first agent mapped to a capability on the orchestrator.

        Args:
            capability: Capability key (e.g. review, security).

        Returns:
            First mapped agent_id, or None when unknown.
        """
        orch = self._orchestrator
        mapped: List[str] = []
        if hasattr(orch, "get_capabilities"):
            mapped = list((orch.get_capabilities() or {}).get(capability) or [])
        elif hasattr(orch, "CAPABILITY_MAP"):
            mapped = list(getattr(orch, "CAPABILITY_MAP").get(capability) or [])
        elif hasattr(orch, "_capability_map"):
            mapped = list(getattr(orch, "_capability_map").get(capability) or [])
        return mapped[0] if mapped else None

    async def award(self, bid: Bid, task_context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Award task to the winning bidder and execute via orchestrator.spawn.

        Records ``learn_from_execution`` from the real spawn outcome
        (success iff status == \"matched\").

        Args:
            bid: Winning bid (agent_id + capability).
            task_context: Dict with task / session_id / source_agent_id.

        Returns:
            Spawn result dict, or None if orchestrator returns None.
        """
        result = await self._orchestrator.spawn(
            bid.capability,
            task_context.get("task", ""),
            task_context.get("session_id", ""),
            source_agent_id=task_context.get("source_agent_id", ""),
            preferred_agent_id=bid.agent_id,
        )
        self.learn_from_execution(
            bid.agent_id,
            success=bool(result and result.get("status") == "matched"),
        )
        # Log for audit
        self._bid_history.append({
            "bid": bid.to_dict(),
            "task": task_context.get("task", "")[:200],
            "timestamp": time.time(),
        })
        return result

    async def execute_swarm(
        self,
        task: str,
        session_id: str,
        *,
        source_agent_id: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Full Contract Net Protocol: announce → bid → award.

        Capability list is resolved from orchestrator.get_capabilities(),
        CAPABILITY_MAP, or CAPABILITY_PATTERNS (in that order). No-bid path
        falls back to DynamicOrchestrator sense_gap + spawn, with learn when
        a mapped agent_id is known.

        Args:
            task: Task text for bidding / fallback gap detection.
            session_id: Session id passed through to spawn.
            source_agent_id: Calling agent id for audit / isolation.

        Returns:
            Spawn result from award or fallback, or None if no path fires.
        """
        caps: List[str] = []
        orch = self._orchestrator
        if hasattr(orch, "get_capabilities"):
            caps = list((orch.get_capabilities() or {}).keys())
        elif hasattr(orch, "CAPABILITY_MAP"):
            caps = list(getattr(orch, "CAPABILITY_MAP").keys())
        if not caps and hasattr(orch, "CAPABILITY_PATTERNS"):
            caps = sorted({c for _, c in orch.CAPABILITY_PATTERNS})
        bids = await self.announce(task, caps)

        if not bids:
            # Fallback: No agent bid → route through DynamicOrchestrator (Phase 32)
            logger.info("[swarm] no bids → falling back to orchestrator")
            gap = await self._orchestrator.sense_gap(task, source_agent_id)
            if gap:
                result = await self._orchestrator.spawn(
                    gap["capability"], task, session_id,
                    source_agent_id=source_agent_id,
                )
                # Learn when capability maps to a known agent; skip if unknown.
                agent_id = self._mapped_agent_for_capability(gap["capability"])
                if agent_id:
                    self.learn_from_execution(
                        agent_id,
                        success=bool(result and result.get("status") == "matched"),
                    )
                return result
            return None

        # Phase 2: Award to highest bidder
        winner = bids[0]
        self._total_swarms += 1

        logger.info(
            "[swarm] awarded: %s (score=%.3f, %d other bids)",
            winner.agent_id, winner.score, len(bids) - 1,
        )

        return await self.award(winner, {
            "task": task,
            "session_id": session_id,
            "source_agent_id": source_agent_id,
        })

    def stats(self) -> Dict[str, Any]:
        """Return in-memory swarm counters for diagnostics.

        Returns:
            Dict with agents_registered, total_swarms, bid history, thresholds.
        """
        return {
            "agents_registered": len(self._profiles),
            "total_swarms": self._total_swarms,
            "bid_history_count": len(self._bid_history),
            "min_bid_score": self.MIN_BID_SCORE,
            "cold_start_bonus": self.COLD_START_BONUS,
            "recent_bids": self._bid_history[-3:],
        }


# ── Singleton ──

_broker: Optional[SwarmBroker] = None


def get_swarm_broker() -> SwarmBroker:
    """Return process-wide SwarmBroker singleton (lazy init).

    Returns:
        Shared SwarmBroker bound to get_dynamic_orchestrator().
    """
    global _broker
    if _broker is None:
        from core.harness.coordination.dynamic_orchestrator import get_dynamic_orchestrator
        _broker = SwarmBroker(get_dynamic_orchestrator())
    return _broker
