"""N10 deepen：知识域 gold 评测流水线；accuracy/certified 恒 false。"""
from __future__ import annotations

from pathlib import Path

import pytest

from core.api.core_facade import (
    evaluate_knowledge_gold_eval_gate,
    llm_judge_object_equiv as facade_llm_judge,
    run_knowledge_gold_eval_suite,
)
from core.apps.evaluation.knowledge_gold_eval import (
    KnowledgeGoldEvalError,
    evaluate_knowledge_gold_eval_gate as core_gate,
    llm_judge_object_equiv,
    register_gold_dataset,
    run_knowledge_gold_eval_suite as core_suite,
)

ROOT = Path(__file__).resolve().parents[6]


@pytest.mark.asyncio
async def test_suite_and_gate_honesty():
    suite = await core_suite()
    assert suite["ok"] is True
    assert suite["passed"] == 8
    assert suite["certified"] is False
    assert suite["n10_full_conformance"] is False
    assert suite["accuracy_claim"] is False
    assert suite.get("n10_gold_eval_freeze") is True
    ids = {c["id"] for c in suite["cases"]}
    assert "llm_judge_opt_in" in ids
    assert "llm_judge_unavailable" in ids
    gate = core_gate(suite)
    assert gate["ok"] is True
    bad = dict(suite)
    bad["accuracy_claim"] = True
    honesty = core_gate(bad)
    assert honesty["ok"] is False
    assert "honesty_accuracy_claim_forbidden" in honesty["issues"]


@pytest.mark.asyncio
async def test_llm_judge_unavailable_default():
    r = await llm_judge_object_equiv(expected="opened", actual="open")
    assert r["status"] == "llm_judge_unavailable"
    assert r["matched"] is False
    assert r["accuracy_claim"] is False
    assert r["certified"] is False
    fr = await facade_llm_judge(expected="a", actual="b")
    assert fr["status"] == "llm_judge_unavailable"
    assert fr["certified"] is False


@pytest.mark.asyncio
async def test_facade_suite():
    suite = await run_knowledge_gold_eval_suite()
    assert suite["ok"] is True
    gate = evaluate_knowledge_gold_eval_gate(suite)
    assert gate["ok"] is True
    assert gate["certified"] is False
    assert gate["accuracy_claim"] is False


def test_register_requires_cases(tmp_path):
    db = str(tmp_path / "gold.sqlite3")
    with pytest.raises(KnowledgeGoldEvalError, match="cases_required"):
        register_gold_dataset(
            tenant_id="t1",
            domain_id="suite-domain",
            version="v1",
            cases=[],
            db_path=db,
        )


def test_docs_and_wiring_state():
    # F2：实现在 apps/evaluation；knowledge_pipeline 仅为 compat shim
    mod = (
        ROOT
        / "aiPlat-core"
        / "core"
        / "apps"
        / "evaluation"
        / "knowledge_gold_eval.py"
    )
    text = mod.read_text(encoding="utf-8")
    assert "run_knowledge_gold_eval_pipeline" in text
    assert "accuracy_claim" in text
    facade = ROOT / "aiPlat-core" / "core" / "api" / "core_facade.py"
    assert "run_knowledge_gold_eval_suite" in facade.read_text(encoding="utf-8")
    route = (
        ROOT
        / "aiPlat-platform"
        / "apps"
        / "fde"
        / "api"
        / "knowledge_gold_eval_routes.py"
    )
    assert "register_knowledge_gold_dataset" in route.read_text(encoding="utf-8")
    router = ROOT / "aiPlat-platform" / "apps" / "fde" / "api" / "router.py"
    assert "knowledge_gold_eval_routes" in router.read_text(encoding="utf-8")
