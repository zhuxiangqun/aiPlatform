"""Harness S1：同模架构对照 → release_input.selection。"""
from __future__ import annotations

from pathlib import Path

from core.apps.eval.service.release_input import run_s1_and_normalize_release_input
from core.harness.meta.architecture_experiment_s1 import (
    choose_architecture_within_noise,
    default_experiments_dir,
    run_architecture_experiment_s1,
)


def test_default_s1_picks_simpler_within_noise():
    root = default_experiments_dir()
    assert (root / "default.s1.yaml").is_file()
    result = run_architecture_experiment_s1("default.s1", experiments_dir=root)
    assert result["ok"] is True
    assert result["chosen_architecture"] == "single_agent_skills"
    assert result["simpler_wins_within_noise"] is True
    assert result["accuracy_claim"] is False
    assert result["model_id"] == "demo-model"


def test_choose_outside_noise_keeps_top_score():
    decision = choose_architecture_within_noise(
        [
            {"architecture": "multi", "score": 0.95},
            {"architecture": "single_agent_skills", "score": 0.80},
        ],
        noise_band=0.02,
    )
    assert decision["chosen_architecture"] == "multi"
    assert decision["simpler_wins_within_noise"] is False


def test_model_mismatch_rejects():
    import tempfile

    text = """
experiment_id: bad.s1
noise_band: 0.05
candidates:
  - architecture: multi
    score: 0.9
    model_id: a
  - architecture: single_agent_skills
    score: 0.9
    model_id: b
"""
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "bad.s1.yaml"
        p.write_text(text, encoding="utf-8")
        result = run_architecture_experiment_s1(str(p))
        assert result["ok"] is False
        assert "model_mismatch" in str(result.get("reason") or "")


def test_s1_normalize_release_input():
    s1, ri = run_s1_and_normalize_release_input(
        "default.s1", experiments_dir=default_experiments_dir()
    )
    assert s1["ok"] is True
    assert ri is not None
    assert ri["selection"]["experiment_id"] == "default.s1"
    assert ri["selection"]["chosen_architecture"] == "single_agent_skills"
    assert ri["selection"]["simpler_wins_within_noise"] is True
    assert ri["honesty"]["accuracy_claim"] is False
