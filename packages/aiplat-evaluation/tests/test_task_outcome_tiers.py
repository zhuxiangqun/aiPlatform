"""四档任务完成率（eval.task_outcome.v0）单测。"""
from __future__ import annotations

from app.scoring.task_outcome_tiers import (
    classify_from_match_counts,
    classify_set_match_outcome,
    tally_task_outcomes,
)


def test_soft_set_complete_ignores_line_desc_drift():
    gold = [
        {"file": "app/auth.py", "line": 42, "severity": "P0", "description": "SQL via f-string"},
        {"file": "app/auth.py", "line": 88, "severity": "P1", "description": "Password logged"},
    ]
    predicted = [
        {"file": "app/auth.py", "line": 41, "severity": "P0", "description": "SQL injection f-string"},
        {"file": "app/auth.py", "line": 90, "severity": "P1", "description": "plaintext password log"},
    ]
    assert classify_set_match_outcome(predicted=predicted, gold=gold) == "complete"


def test_partial_and_incorrect():
    gold = [{"file": "a.py", "severity": "P0"}]
    assert (
        classify_set_match_outcome(
            predicted=[{"file": "a.py", "severity": "P0"}, {"file": "b.py", "severity": "P1"}],
            gold=gold,
        )
        == "partial"
    )
    assert (
        classify_set_match_outcome(
            predicted=[{"file": "other.py", "severity": "P2"}],
            gold=gold,
        )
        == "incorrect_failure"
    )
    assert (
        classify_set_match_outcome(predicted=[], gold=gold, expected_failure=True)
        == "correct_failure"
    )


def test_classify_from_match_counts():
    assert classify_from_match_counts(tp=2, fp=0, fn=0) == "complete"
    assert classify_from_match_counts(tp=1, fp=1, fn=0) == "partial"
    assert classify_from_match_counts(tp=0, fp=1, fn=1) == "incorrect_failure"
    assert classify_from_match_counts(tp=0, fp=0, fn=1, expected_failure=True) == "correct_failure"


def test_tally_honesty():
    out = tally_task_outcomes(["complete", "complete", "partial", "incorrect_failure"])
    assert out["accuracy_claim"] is False
    assert out["n"] == 4
    assert out["counts"]["complete"] == 2
    assert out["complete_rate"] == 0.5
    assert out["unknown_tiers"] == []
