"""隐式反馈优先级 → ephemeral overlay（神经层首条接线）。"""
from __future__ import annotations

import core.services.implicit_feedback as mod
from core.services.implicit_feedback import (
    build_priority_overlay,
    inject_priority_hint_overlay,
)


def _fresh_collector(monkeypatch):
    monkeypatch.delenv("AIPLAT_PRIORITY_HINT_OVERLAY", raising=False)
    monkeypatch.delenv("AIPLAT_PRIORITY_HINT_MIN_SAMPLES", raising=False)
    mod._collector = None
    return mod.get_implicit_feedback_collector()


def test_priority_hint_gated_until_samples(monkeypatch):
    c = _fresh_collector(monkeypatch)
    monkeypatch.setenv("AIPLAT_PRIORITY_HINT_MIN_SAMPLES", "5")
    assert c.get_priority_hint(require_samples=True) == ""
    assert c.get_priority_hint(require_samples=False)
    c._sample_count = 5
    assert "优先" in c.get_priority_hint(require_samples=True)


def test_build_overlay_empty_without_samples(monkeypatch):
    _fresh_collector(monkeypatch)
    monkeypatch.setenv("AIPLAT_PRIORITY_HINT_MIN_SAMPLES", "5")
    assert build_priority_overlay() == ""


def test_inject_overlay_ephemeral_layer(monkeypatch):
    c = _fresh_collector(monkeypatch)
    monkeypatch.setenv("AIPLAT_PRIORITY_HINT_MIN_SAMPLES", "1")
    c._sample_count = 1
    c._objective_weights = {"accuracy": 0.2, "speed": 0.1, "conciseness": 0.7}
    msgs = [
        {"role": "system", "content": "stable identity"},
        {"role": "user", "content": "hi"},
    ]
    out = inject_priority_hint_overlay(msgs)
    assert len(out) == 3
    eph = out[1]
    assert eph["role"] == "system"
    assert eph.get("metadata", {}).get("layer") == "ephemeral"
    assert "[PRIORITY HINT]" in eph["content"]
    assert "简洁" in eph["content"]
    assert out[0]["content"] == "stable identity"
    # idempotent
    out2 = inject_priority_hint_overlay(out)
    assert sum(1 for m in out2 if "[PRIORITY HINT]" in str(m.get("content") or "")) == 1


def test_overlay_can_disable(monkeypatch):
    c = _fresh_collector(monkeypatch)
    monkeypatch.setenv("AIPLAT_PRIORITY_HINT_MIN_SAMPLES", "1")
    monkeypatch.setenv("AIPLAT_PRIORITY_HINT_OVERLAY", "false")
    c._sample_count = 10
    assert build_priority_overlay() == ""
