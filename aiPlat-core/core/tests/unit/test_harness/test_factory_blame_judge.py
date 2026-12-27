"""factory_blame_judge：无 endpoint / 候选不足时必须安全回落 None。"""

from __future__ import annotations

from core.harness.execution.factory_blame_judge import judge_factory_blame_owner


def test_judge_returns_none_when_fewer_than_two_candidates() -> None:
    """单候选不做 Ollaya 裁决。"""
    assert (
        judge_factory_blame_owner(
            blame_by_bug=[{"bug_id": "B1", "reason": "x", "owner_agent_id": "qa_agent"}],
            candidate_agents=["qa_agent"],
        )
        is None
    )


def test_judge_returns_none_without_decision_endpoint(monkeypatch) -> None:
    """未配置 DecisionClient endpoint 时返回 None（调用方走契约启发式）。"""
    from dataclasses import dataclass

    @dataclass
    class _Cfg:
        endpoint: str = ""
        enabled: bool = False
        sample_rate: float = 0.0
        timeout_ms: int = 200

    import core.harness.decision_shadow.config as cfg_mod

    monkeypatch.setattr(cfg_mod, "load_decision_shadow_config", lambda: _Cfg())
    out = judge_factory_blame_owner(
        blame_by_bug=[
            {"bug_id": "B1", "reason": "missing:foo", "owner_agent_id": "qa_agent"},
            {"bug_id": "B2", "reason": "empty_reply", "owner_agent_id": "agent_engineer"},
        ],
        candidate_agents=["qa_agent", "agent_engineer"],
        team_stages=[
            {"agent_id": "qa_agent", "agent_name": "QA"},
            {"agent_id": "agent_engineer", "agent_name": "Engineer"},
        ],
    )
    assert out is None
