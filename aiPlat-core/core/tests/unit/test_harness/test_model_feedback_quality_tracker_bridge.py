"""model_feedback → QualityTracker 神经层桥接（避免双重 EMA）。"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from core.harness.routing.model_feedback import (
    compute_raw_quality,
    raw_to_normalized,
    record_model_quality,
)


def test_record_pushes_normalized_not_disk_ema(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    tracker = MagicMock()
    issues = [{"severity": "error"}]
    expected = raw_to_normalized(compute_raw_quality(issues))
    with patch(
        "infra.management.model.quality_validator.get_quality_tracker",
        return_value=tracker,
    ):
        disk = record_model_quality("m1", "agent_creation", issues)
    tracker.update.assert_called_once_with("m1", "agent_creation", expected)
    # 盘上仍写 EMA，且与传给 tracker 的 normalized 不必相等
    assert isinstance(disk, float)
    qpath = tmp_path / "model_quality" / "m1_agent_creation.json"
    assert qpath.exists()


def test_record_skips_tracker_on_empty_model(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    tracker = MagicMock()
    with patch(
        "infra.management.model.quality_validator.get_quality_tracker",
        return_value=tracker,
    ):
        assert record_model_quality("", "agent_creation", []) == 0.0
    tracker.update.assert_not_called()


def test_clean_audit_pushes_positive_delta(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    tracker = MagicMock()
    with patch(
        "infra.management.model.quality_validator.get_quality_tracker",
        return_value=tracker,
    ):
        record_model_quality("m2", "agent_creation", [])
    delta = tracker.update.call_args[0][2]
    assert delta > 0
