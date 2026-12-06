"""ConvergenceEngine skill_weight → SkillRegistry.apply_convergence 接线单测。"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from core.apps.skills.registry import SkillBindingStats
from core.harness.knowledge.convergence_engine import ConvergenceEngine


def _similar_atoms(domain: str = "ops", n: int = 3):
    """构造同域、高 token 重叠原子，足以触发 skill_weight 聚类。"""
    return [
        {
            "id": f"atom-{i}",
            "name": "fix auth login flow check",
            "source_doc_id": f"{domain}/doc-{i}",
        }
        for i in range(n)
    ]


def test_skill_convergence_calls_apply_convergence():
    engine = ConvergenceEngine()
    engine._config = {
        "skill_weight": {
            "min_similar_atoms": 3,
            "similarity_threshold": 0.65,
            "damping": 0.3,
            "max_skills": 5,
        }
    }
    engine._initialized = True

    stats = SkillBindingStats(
        skill_id="ops_helper",
        bound_agents=["ops_agent"],
        total_executions=12,
    )
    mock_sr = MagicMock()
    mock_sr._binding_stats = {"ops_helper": stats}
    mock_sr.apply_convergence = MagicMock(
        return_value={
            "skill": "ops_helper",
            "old_pass_rate": 0.5,
            "new_pass_rate": 0.545,
            "effective_delta": 0.045,
        }
    )

    with patch(
        "core.api.core_facade.get_skill_registry", return_value=mock_sr
    ):
        with patch.object(engine, "_write_convergence_record"):
            results = engine._check_skill_convergence(_similar_atoms())

    mock_sr.apply_convergence.assert_called()
    assert results
    assert results[0]["trigger"] == "skill_weight"
    assert results[0]["skill"] == "ops_helper"
    assert results[0]["delta"] == 0.045


def test_skill_convergence_empty_registry_is_noop():
    engine = ConvergenceEngine()
    engine._config = {
        "skill_weight": {
            "min_similar_atoms": 3,
            "similarity_threshold": 0.65,
            "damping": 0.3,
        }
    }
    engine._initialized = True

    mock_sr = MagicMock()
    mock_sr._binding_stats = {}

    with patch(
        "core.api.core_facade.get_skill_registry", return_value=mock_sr
    ):
        results = engine._check_skill_convergence(_similar_atoms())

    assert results == []
    mock_sr.apply_convergence.assert_not_called()
