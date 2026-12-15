"""test_experience_feedback.py — L2 经验回写状态机测试。

覆盖：登记（含置信度门槛/合并）→ 两次独立验证 → 升级（低风险自动/高风险人工确认）
→ 失败重置/经验无效，以及 CLI 冒烟。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from governance.experience_feedback import (  # noqa: E402
    ExperienceStore,
    MIN_CONFIDENCE,
    PROMOTE_THRESHOLD,
    build_guard_promote_stub,
    register_failure,
    record_verification,
)


def test_build_guard_promote_stub_infers_kinds():
    es = build_guard_promote_stub("coreapi-direct-import", "frontend import coreApi.ts")
    assert es["guard_kind"] == "eslint"
    assert "no-restricted" in es["patch_stub"]
    assert "fix root cause" in es["patch_stub"]

    py = build_guard_promote_stub("kernel_agnostic-leak", "constitution pytest agent_id ==")
    assert py["guard_kind"] == "constitution_pytest"
    assert "assert False" in py["patch_stub"]

    ag = build_guard_promote_stub("layer-boundary", "platform imported harness internals")
    assert ag["guard_kind"] == "arch_guard"
    assert "grep_forbidden" in ag["patch_stub"]
    assert "CLAUDE.md" in ag["patch_stub"]


@pytest.fixture()
def store(tmp_path):
    return ExperienceStore(str(tmp_path / "exp.json"))


# ── 登记 ──
def test_register_creates_pending(store):
    r = store.register_failure("rag-missing-source", "RAG 回答缺失检索来源",
                               source="evidence_tree", confidence=0.9)
    assert r["registered"] is True
    recs = store.status("rag-missing-source")
    assert len(recs) == 1
    assert recs[0]["status"] == "pending"
    assert recs[0]["verify_count"] == 0
    env = recs[0].get("evidence_envelope") or r.get("evidence_envelope")
    assert isinstance(env, dict)
    assert env.get("confidence") in ("derived", "measured")
    assert env.get("evidence")
    assert env.get("limitations")


def test_register_rejects_speculative_empty_envelope(store):
    r = store.register_failure(
        "guess-only",
        "纯猜测无证据",
        confidence=0.9,
        evidence_envelope={
            "status": "confirmed",
            "confidence": "speculative",
            "evidence": [],
            "limitations": [],
        },
    )
    assert r["registered"] is False
    assert r["reason"] in (
        "envelope_speculative_no_evidence",
        "envelope_confidence_below_threshold",
    )
    assert store.status() == []


def test_register_below_confidence_rejected(store):
    r = store.register_failure("rag-missing-source", "低置信度失败",
                               source="evidence_tree", confidence=0.5)
    assert r["registered"] is False
    assert r["reason"] == "confidence_below_threshold"
    assert store.status() == []  # 未落盘


def test_register_same_rule_merges(store):
    store.register_failure("arch-guard-fail", "守卫失败", source="architecture_guard", confidence=0.9)
    r2 = store.register_failure("arch-guard-fail", "守卫失败", source="evidence_tree", confidence=0.9)
    assert r2["merged"] is True
    assert r2["occurrences"] == 2
    recs = store.status("arch-guard-fail")
    assert len(recs) == 1
    assert "evidence_tree" in recs[0]["sources"]


# ── 两次独立验证 → 升级（低风险自动） ──
def test_two_independent_success_promotes_low_risk(store):
    store.register_failure("rule-a", "经验A", confidence=0.9, risk="low")
    r1 = store.record_verification("rule-a", "case-1", "success")
    assert r1["verified"] is True and r1["count"] == 1
    assert r1["promote_pending"] == 1
    r2 = store.record_verification("rule-a", "case-2", "success")
    assert r2["promoted"] is True
    assert r2["require_review"] is False
    rec = store.status("rule-a")[0]
    assert rec["status"] == "promoted"
    assert rec["verify_count"] == PROMOTE_THRESHOLD
    assert rec["promote_draft"] and "rule-a" in rec["promote_draft"]
    assert rec.get("guard_kind") in ("arch_guard", "eslint", "constitution_pytest")
    assert rec.get("patch_stub") and "gotcha_" in rec["patch_stub"]
    assert "guard_kind=" in rec["promote_draft"]
    assert r2.get("guard_kind") == rec["guard_kind"]


def test_same_case_duplicate_not_counted(store):
    store.register_failure("rule-a", "经验A", confidence=0.9, risk="low")
    store.record_verification("rule-a", "case-1", "success")
    r = store.record_verification("rule-a", "case-1", "success")
    assert r["duplicate_case"] is True
    assert store.status("rule-a")[0]["verify_count"] == 1


# ── 失败重置 / 经验无效 ──
def test_failure_resets_progress(store):
    store.register_failure("rule-a", "经验A", confidence=0.9, risk="low")
    store.record_verification("rule-a", "case-1", "success")
    r = store.record_verification("rule-a", "case-2", "fail")
    assert r["verified"] is False and r["count"] == 0
    rec = store.status("rule-a")[0]
    assert rec["verify_count"] == 0
    assert rec["status"] == "pending"  # 未失效（仅 1 次失败）


def test_two_failures_rejects(store):
    store.register_failure("rule-a", "经验A", confidence=0.9, risk="low")
    store.record_verification("rule-a", "case-1", "fail")
    r = store.record_verification("rule-a", "case-2", "fail")
    assert r["status"] == "rejected"
    assert store.status("rule-a")[0]["status"] == "rejected"


# ── 高风险升级需人工确认 ──
def test_high_risk_requires_review(store):
    store.register_failure("rule-h", "高风险经验", confidence=0.9, risk="high")
    store.record_verification("rule-h", "case-1", "success")
    r = store.record_verification("rule-h", "case-2", "success")
    assert r["require_review"] is True
    rec = store.status("rule-h")[0]
    assert rec["status"] == "promoted:review"
    # 未确认前不算最终 promoted
    r2 = store.confirm_promotion("rule-h", accept=True)
    assert r2["status"] == "promoted"
    # 拒绝路径
    store.register_failure("rule-h2", "高风险经验2", confidence=0.9, risk="high")
    store.record_verification("rule-h2", "c1", "success")
    store.record_verification("rule-h2", "c2", "success")
    r3 = store.confirm_promotion("rule-h2", accept=False)
    assert r3["status"] == "rejected"


# ── CLI 冒烟 ──
def test_cli_register_status(tmp_path):
    exp_file = str(tmp_path / "exp.json")
    env = {**os.environ, "AIPLAT_EXPERIENCE_FILE": exp_file}
    script = Path(__file__).resolve().parents[1] / "governance/experience_feedback/experience_feedback.py"
    r = subprocess.run([sys.executable, str(script), "--register",
                        "--rule", "cli-rule", "--content", "CLI 经验",
                        "--confidence", "0.9"], capture_output=True, text=True, env=env)
    assert r.returncode == 0
    assert json.loads(r.stdout)["registered"] is True
    s = subprocess.run([sys.executable, str(script), "--status"],
                       capture_output=True, text=True, env=env)
    assert json.loads(s.stdout)[0]["rule_id"] == "cli-rule"


def test_register_helper_signature():
    # 顶层便捷函数可用（供 architecture_guard 接线）
    assert callable(register_failure)
    assert callable(record_verification)


def test_publish_promoted_to_team_brain(monkeypatch):
    """promoted gotcha → CoreFacade.publish_team_brain_manual（Team Brain Auto-Recall）。"""
    import types
    from governance.experience_feedback import experience_feedback as ef

    calls: list = []

    facade = types.ModuleType("core.api.core_facade")

    def _publish(**kwargs):
        calls.append(kwargs)
        return {"key": f"team_solution:manual:{kwargs.get('title')}"}

    facade.publish_team_brain_manual = _publish  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "core.api.core_facade", facade)
    # parent packages may already exist; only need facade module for import inside helper
    if "core" not in sys.modules:
        monkeypatch.setitem(sys.modules, "core", types.ModuleType("core"))
    if "core.api" not in sys.modules:
        monkeypatch.setitem(sys.modules, "core.api", types.ModuleType("core.api"))

    ef._publish_promoted_to_team_brain(
        {"rule_id": "gotcha-redis", "content": "Use singleflight for hot keys", "source": "unit"}
    )
    assert calls and calls[0]["title"] == "experience:gotcha-redis"
    assert "singleflight" in calls[0]["summary"]

    calls.clear()
    ef._publish_promoted_to_team_brain({"rule_id": "empty", "content": "   "})
    assert calls == []
