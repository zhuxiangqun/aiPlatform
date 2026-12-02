"""default-path：constraint-layers / wiki-rebuild / code_review_gold / change-control Session note。"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_constraint_evaluate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "constraint_eval_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import constraint_layers_routes as cl_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_knowledge_constraint_stack",
        lambda **_k: {"run_id": rid, "ok": True},
    )

    body = cl_mod.StackBody(risk_level="medium")
    out = await cl_mod.evaluate_constraint_stack_route(body=body)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.constraint_layers.evaluate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_constraint_suite_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "constraint_suite_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import constraint_layers_routes as cl_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.run_constraint_layers_suite",
        lambda: {"run_id": rid, "ok": True},
    )

    out = await cl_mod.run_constraint_layers_suite_route()
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.constraint_layers.suite"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_rebuild_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "wiki_rebuild_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import wiki_rebuild_routes as wr_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.fact_ledger_project_to_wiki",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )

    body = wr_mod.WikiRebuildBody(rebuild_mode="exact")
    out = await wr_mod.project_facts_to_wiki_route(
        body=body, tenant_id="t1", domain_id="d1"
    )
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.wiki_rebuild.run"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_code_review_gold_evaluate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_cr_gold"
    rid = "cr_gold_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.eval.api import code_review_gold as cr_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.run_code_review_gold_eval",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )
    monkeypatch.setattr(
        "core.api.core_facade.attach_eval_protocol",
        lambda payload, *_a, **_k: payload,
    )
    monkeypatch.setattr(
        "core.api.core_facade.eval_protocol_from_gold",
        lambda **_k: {},
    )

    out = await cr_mod.evaluate_gold(
        {"session_id": sid, "profile": "balanced"}, _auth="t"
    )
    assert (out.get("data") or {}).get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "eval.code_review_gold.evaluate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_code_review_gold_reevaluate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_cr_gold_re"
    rid = "cr_gold_re_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.eval.api import code_review_gold as cr_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.reevaluate_code_review_gold",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )
    monkeypatch.setattr(
        "core.api.core_facade.attach_eval_protocol",
        lambda payload, *_a, **_k: payload,
    )
    monkeypatch.setattr(
        "core.api.core_facade.eval_protocol_from_gold",
        lambda **_k: {},
    )

    out = await cr_mod.reevaluate_gold(
        {"session_id": sid, "profile": "balanced"}, _auth="t"
    )
    assert (out.get("data") or {}).get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "eval.code_review_gold.reevaluate"
        for e in (evs or [])
    )


def test_change_control_apply_wires_session_note():
    """change-control apply 路径过重；接线断言 source + note_external_resume。"""
    root = Path(__file__).resolve().parents[5]
    path = root / "aiPlat-platform" / "api" / "routers" / "change_control.py"
    text = path.read_text(encoding="utf-8")
    assert "note_external_resume" in text
    assert 'source="change_control.apply_engine_skill_md"' in text
