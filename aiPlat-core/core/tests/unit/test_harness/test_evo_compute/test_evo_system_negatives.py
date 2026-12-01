"""附录 N.2 负向用例套件。"""
from __future__ import annotations

from core.api import core_facade as facade
from core.apps.evaluation.evo_compute_negatives_suite import (
    evaluate_evo_system_negatives_gate,
    run_evo_system_negatives_suite,
)


def test_negatives_suite_and_gate(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    suite = run_evo_system_negatives_suite()
    assert suite["ok"] is True
    assert suite["passed"] == suite["total"]
    assert suite["n21_core_negatives_ok"] is True
    assert suite["n22_extended_negatives_ok"] is True
    assert suite["core_ready"] is False
    assert suite["certified"] is False
    assert suite["e5_claimed"] is False
    gate = evaluate_evo_system_negatives_gate(suite)
    assert gate["ok"] is True
    assert gate["core_ready"] is False
    assert gate["certified"] is False

    fs = facade.run_evo_system_negatives_suite_facade()
    assert fs["ok"] is True
    assert fs["core_ready"] is False
