"""Phase 0：harness_intent / harness_change / 软推荐。"""
from __future__ import annotations

import json

from core.harness.execution.factory_artifact_sanitize import sanitize_architecture_artifact
from core.harness.meta.harness_placement import (
    normalize_harness_intent,
    soft_recommend_architecture_mode,
    validate_harness_change,
)


def test_normalize_harness_intent_defaults_and_warns():
    hi, warns = normalize_harness_intent(
        {
            "context_isolation": "bogus",
            "parallelism": "serial",
            "multi_model_debate": "no",
            "content_split": {"durable_sops": ["a"], "volatile_docs": ["faq"]},
        }
    )
    assert hi is not None
    assert hi["context_isolation"] == "unknown"
    assert any("context_isolation_invalid" in w for w in warns)
    assert hi["content_split"]["durable_sops"] == ["a"]


def test_soft_recommend_forbids_default_multi():
    hi, _ = normalize_harness_intent(
        {
            "context_isolation": "not_need",
            "parallelism": "serial",
            "multi_model_debate": "no",
        }
    )
    rec = soft_recommend_architecture_mode(hi)
    assert rec["recommended"] == "single_agent_skills"
    assert rec["forbid_default_multi"] is True


def test_validate_harness_change_warn_missing_layer():
    r = validate_harness_change(None, hard=False)
    assert r["ok"] is True
    assert "harness_change_missing" in r["warnings"]
    r2 = validate_harness_change(
        {"layer": "skill_sop", "action": "modify", "rationale": "x"}, hard=False
    )
    assert r2["ok"] is True
    assert r2["normalized"]["layer"] == "skill_sop"
    assert not r2["warnings"]


def test_sanitize_architecture_preserves_harness_intent():
    raw = json.dumps(
        {
            "title": "demo",
            "architecture_mode": "agent",
            "agents": [{"name": "worker", "role": "worker", "skills": ["video_qa"]}],
            "skill_routing": {"video_qa": "worker"},
            "harness_intent": {
                "context_isolation": "not_need",
                "parallelism": "serial",
                "multi_model_debate": "no",
            },
        },
        ensure_ascii=False,
    )
    out, meta = sanitize_architecture_artifact(raw, architecture_mode="agent")
    obj = json.loads(out)
    assert isinstance(obj.get("harness_intent"), dict)
    assert obj["harness_intent"]["parallelism"] == "serial"
    assert meta.get("harness_intent_normalized") is True
    assert meta.get("architecture_mode_soft_recommend", {}).get("forbid_default_multi") is True


def test_sanitize_soft_blocks_default_multi_to_agent():
    """forbid_default_multi 时 multi → soft-block 为 agent。"""
    raw = json.dumps(
        {
            "title": "demo",
            "architecture_mode": "multi_agent",
            "agents": [{"name": "a", "role": "worker", "skills": ["s1"]}],
            "skill_routing": {"s1": "a"},
            "harness_intent": {
                "context_isolation": "not_need",
                "parallelism": "serial",
                "multi_model_debate": "no",
            },
        },
        ensure_ascii=False,
    )
    out, meta = sanitize_architecture_artifact(raw, architecture_mode="agent")
    obj = json.loads(out)
    assert obj.get("architecture_mode") == "agent"
    assert meta.get("soft_blocked_default_multi") is True
