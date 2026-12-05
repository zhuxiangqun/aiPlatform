"""PatternCache.match → ephemeral [PATTERN HINT]（禁 auto skip_stages）。"""
from __future__ import annotations

import pytest

import core.harness.execution.pattern_cache as mod
from core.harness.execution.pattern_cache import (
    format_pattern_hint,
    inject_pattern_hint_overlay,
)


def _fresh(monkeypatch):
    monkeypatch.delenv("AIPLAT_PATTERN_HINT_OVERLAY", raising=False)
    monkeypatch.setenv("AIPLAT_PATTERN_CACHE_ENABLED", "true")
    monkeypatch.setenv("AIPLAT_PATTERN_CACHE_HIT_THRESHOLD", "3")
    mod._cache = None
    return mod.get_pattern_cache()


def test_format_pattern_hint_advisory():
    text = format_pattern_hint(
        {
            "task_type": "retrieval_qa",
            "use_tools": ["wiki_retrieve"],
            "use_skills": [],
            "retrieval_strategy": "fts5",
            "hit_count": 3,
            "success_rate": "3/3",
        }
    )
    assert "[PATTERN HINT]" in text
    assert "advisory" in text
    assert "not auto skip_stages" in text
    assert "wiki_retrieve" in text


@pytest.mark.asyncio
async def test_inject_below_threshold_no_overlay(monkeypatch):
    cache = _fresh(monkeypatch)
    await cache.store("agent_a", "python version features", {"use_tools": ["wiki_retrieve"]})
    await cache.store("agent_a", "python version features", {"use_tools": ["wiki_retrieve"]})
    msgs = [
        {"role": "system", "content": "stable"},
        {"role": "user", "content": "python version features"},
    ]
    out = await inject_pattern_hint_overlay(msgs, domain_id="agent_a")
    assert all("[PATTERN HINT]" not in str(m.get("content") or "") for m in out)


@pytest.mark.asyncio
async def test_inject_at_threshold_ephemeral(monkeypatch):
    cache = _fresh(monkeypatch)
    path = {"use_tools": ["wiki_retrieve"], "retrieval_strategy": "fts5"}
    for _ in range(3):
        await cache.store("agent_a", "python version features", path)
    msgs = [
        {"role": "system", "content": "stable"},
        {"role": "user", "content": "python version features"},
    ]
    out = await inject_pattern_hint_overlay(msgs, domain_id="agent_a")
    assert len(out) == 3
    eph = out[1]
    assert eph["role"] == "system"
    assert eph.get("metadata", {}).get("layer") == "ephemeral"
    assert "[PATTERN HINT]" in eph["content"]
    assert "not auto skip_stages" in eph["content"]
    assert out[0]["content"] == "stable"
    out2 = await inject_pattern_hint_overlay(out, domain_id="agent_a")
    assert sum(1 for m in out2 if "[PATTERN HINT]" in str(m.get("content") or "")) == 1


@pytest.mark.asyncio
async def test_overlay_can_disable(monkeypatch):
    cache = _fresh(monkeypatch)
    monkeypatch.setenv("AIPLAT_PATTERN_HINT_OVERLAY", "false")
    path = {"use_tools": ["wiki_retrieve"]}
    for _ in range(3):
        await cache.store("agent_a", "python version features", path)
    msgs = [
        {"role": "system", "content": "stable"},
        {"role": "user", "content": "python version features"},
    ]
    out = await inject_pattern_hint_overlay(msgs, domain_id="agent_a")
    assert all("[PATTERN HINT]" not in str(m.get("content") or "") for m in out)
