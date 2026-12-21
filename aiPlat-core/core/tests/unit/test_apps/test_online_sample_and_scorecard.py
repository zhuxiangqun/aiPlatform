"""online_sample + release_scorecard honesty tests."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest


@pytest.fixture()
def sample_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate AIPLAT home + enable sampling into tmp dir.

    Args:
        tmp_path: pytest 临时目录。
        monkeypatch: env 覆盖。
    """
    home = tmp_path / "aiplat"
    home.mkdir()
    sample_dir = home / "org" / "online_sample"
    monkeypatch.setenv("AIPLAT_HOME", str(home))
    monkeypatch.setenv("AIPLAT_ONLINE_SAMPLE_DIR", str(sample_dir))
    monkeypatch.setenv("AIPLAT_ONLINE_SAMPLE_ENABLED", "1")
    monkeypatch.setenv("AIPLAT_ONLINE_SAMPLE_RATE", "1.0")
    monkeypatch.setenv("AIPLAT_ONLINE_SAMPLE_MIN_SAMPLES", "3")
    monkeypatch.setenv("AIPLAT_ONLINE_SAMPLE_WINDOW_DAYS", "30")
    monkeypatch.delenv("AIPLAT_ONLINE_SAMPLE_CONFIG", raising=False)
    return home


def test_default_disabled_never_available(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """默认关闭时 summarize 恒 unavailable。"""
    monkeypatch.delenv("AIPLAT_ONLINE_SAMPLE_ENABLED", raising=False)
    monkeypatch.setenv("AIPLAT_ONLINE_SAMPLE_DIR", str(tmp_path / "os"))
    from core.apps.evaluation import online_sample as osamp

    assert osamp.outcome_log_enabled() is False
    assert osamp.should_sample_run("r1") is False
    summary = osamp.summarize_online_samples()
    assert summary["available"] is False
    assert summary["accuracy_claim"] is False
    assert summary["metrics"] == {}


def test_record_and_summarize_when_enabled(sample_home: Path):
    """开启后写入 JSONL；达 min_samples 后 available + pass_rate。"""
    from core.apps.evaluation import online_sample as osamp

    for i, ok in enumerate([True, True, False, True]):
        osamp.maybe_record_online_sample(
            {
                "_run_id": f"run-{i}",
                "_agent_id": "a1",
                "_agent_row_finalized": ok,
                **({} if ok else {"error": "boom"}),
            }
        )
    path = osamp.online_sample_jsonl_path()
    assert path.is_file()
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) >= 3
    row = json.loads(lines[0])
    assert row.get("accuracy_claim") is False

    summary = osamp.summarize_online_samples()
    assert summary["available"] is True
    assert summary["sampled"] >= 3
    assert summary["pass_rate"] is not None
    assert "online_pass_rate" in summary["metrics"]
    assert summary["accuracy_claim"] is False


def test_below_min_samples_stays_unavailable(sample_home: Path, monkeypatch: pytest.MonkeyPatch):
    """样本不足 min → available=False（禁发明通过率）。"""
    monkeypatch.setenv("AIPLAT_ONLINE_SAMPLE_MIN_SAMPLES", "10")
    from core.apps.evaluation import online_sample as osamp

    osamp.maybe_record_online_sample({"_run_id": "only-one", "_agent_row_finalized": True})
    summary = osamp.summarize_online_samples()
    assert summary["available"] is False
    assert summary["sampled"] == 1
    assert summary["pass_rate"] is None
    assert summary["metrics"] == {}


def test_scorecard_unavailable_without_dims():
    """无测量维 → unavailable。"""
    from core.apps.evaluation.release_scorecard import (
        build_release_scorecard,
        release_decision,
    )

    sc = build_release_scorecard({})
    assert sc["status"] == "unavailable"
    assert sc["accuracy_claim"] is False
    dec = release_decision(sc)
    assert dec["mode"] == "advisory"
    assert dec["status"] == "unavailable"


def test_scorecard_classifies_and_required_mode(monkeypatch: pytest.MonkeyPatch):
    """有维可 go/watch/block；required 模式透出。"""
    from core.apps.evaluation.release_scorecard import (
        build_release_scorecard,
        release_decision,
    )

    sc = build_release_scorecard({"faithfulness": 0.9, "online_pass_rate": 0.85})
    assert sc["status"] == "go"
    assert sc["failed"] == []

    sc_bad = build_release_scorecard({"online_pass_rate": 0.2})
    assert sc_bad["status"] == "block"
    assert "online_pass_rate" in sc_bad["failed"]

    monkeypatch.setenv("AIPLAT_RELEASE_SCORECARD_MODE", "required")
    dec = release_decision(sc_bad)
    assert dec["mode"] == "required"
    assert dec["status"] == "block"
    assert dec["accuracy_claim"] is False

    monkeypatch.setenv("AIPLAT_RELEASE_SCORECARD_MODE", "required")
    dec_empty = release_decision(build_release_scorecard({}))
    # 无实测维不得 required 硬拦
    assert dec_empty["mode"] == "advisory"
    assert dec_empty["status"] == "unavailable"


def test_deterministic_sample_rate(sample_home: Path, monkeypatch: pytest.MonkeyPatch):
    """同一 run_id 在固定 rate 下结果稳定。"""
    monkeypatch.setenv("AIPLAT_ONLINE_SAMPLE_RATE", "0.0")
    from core.apps.evaluation import online_sample as osamp

    assert osamp.should_sample_run("stable-id") is False
    monkeypatch.setenv("AIPLAT_ONLINE_SAMPLE_RATE", "1.0")
    # re-import cfg via functions (reads env each call)
    assert osamp.should_sample_run("stable-id") is True
