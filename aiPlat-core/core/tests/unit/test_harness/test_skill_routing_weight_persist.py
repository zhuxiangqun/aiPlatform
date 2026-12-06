"""技能路由权重落盘：重启后仍可读。"""
from __future__ import annotations

import json

import core.harness.routing.skill_routing as mod


def _reset(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.delenv("AIPLAT_SKILL_WEIGHT_PERSIST", raising=False)
    mod._skill_weights.clear()
    mod._weights_hydrated = False


def test_set_weight_persists_and_rehydrates(monkeypatch, tmp_path):
    _reset(monkeypatch, tmp_path)
    mod.set_skill_weight("skill_a", 2.5)
    path = tmp_path / "routing" / "skill_weights.json"
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert abs(float(data["skill_a"]) - 2.5) < 0.01

    # simulate process restart
    mod._skill_weights.clear()
    mod._weights_hydrated = False
    assert abs(mod.get_skill_weight("skill_a") - 2.5) < 0.01


def test_persist_can_disable(monkeypatch, tmp_path):
    _reset(monkeypatch, tmp_path)
    monkeypatch.setenv("AIPLAT_SKILL_WEIGHT_PERSIST", "false")
    mod.set_skill_weight("skill_b", 3.0)
    assert not (tmp_path / "routing" / "skill_weights.json").exists()
    assert abs(mod.get_skill_weight("skill_b") - 3.0) < 0.01


def test_default_weight_without_entry(monkeypatch, tmp_path):
    _reset(monkeypatch, tmp_path)
    assert mod.get_skill_weight("unknown_skill") == 1.0
