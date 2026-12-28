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
    """未配置 endpoint 时返回 None（调用方走契约启发式）。"""
    import core.harness.decision_shadow as ds

    monkeypatch.setattr(
        ds,
        "independent_decide",
        lambda **kwargs: {"ok": False, "drop_reason": "endpoint_empty"},
    )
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


def test_judge_parses_multi_axis(monkeypatch) -> None:
    """Ollaya 多轴返回 owner + concern + noul + risk。"""
    import core.harness.decision_shadow as ds

    monkeypatch.setattr(
        ds,
        "independent_decide",
        lambda **kwargs: {
            "ok": True,
            "shadow_choice": "frontend_developer",
            "primary_concern": "wrong_impl",
            "passable_noul": 0.77,
            "risk_score": 0.31,
            "confidence": 0.8,
        },
    )
    out = judge_factory_blame_owner(
        blame_by_bug=[
            {"bug_id": "B1", "reason": "page_smoke", "owner_agent_id": "qa_agent"},
        ],
        candidate_agents=["qa_agent", "frontend_developer"],
        team_stages=[
            {"agent_id": "qa_agent", "agent_name": "QA"},
            {"agent_id": "frontend_developer", "agent_name": "FE"},
        ],
    )
    assert out is not None
    assert out["owner_agent_id"] == "frontend_developer"
    assert out["primary_concern"] == "wrong_impl"
    assert out["passable_noul"] == 0.77
    assert out["risk_score"] == 0.31
    assert "concern=wrong_impl" in out["note"]
