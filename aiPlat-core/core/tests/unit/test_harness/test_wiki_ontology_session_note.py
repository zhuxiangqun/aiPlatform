"""default-path：wiki ontology synthesize/infer/golden 登记 note_external_resume。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


@pytest.mark.asyncio
async def test_wiki_ontology_synthesize_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_ont_syn"
    rid = "run_ont_syn"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import wiki_ontology_engine as ont_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(ont_mod, "_req_domain_id", lambda _r: "demo")
    monkeypatch.setattr(ont_mod, "_graph_tenant", lambda: "t1")
    graph = MagicMock()
    graph.__len__ = lambda self: 1
    monkeypatch.setattr(
        "core.api.core_facade.GraphIndex.load",
        lambda *_a, **_k: graph,
    )
    synth = MagicMock()
    synth.synthesize = MagicMock(
        return_value=SimpleNamespace(to_dict=lambda: {"pages": 1})
    )
    monkeypatch.setattr(
        "core.apps.evaluation.knowledge_synthesis.KnowledgeSynthesizer",
        lambda *_a, **_k: synth,
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await ont_mod.run_knowledge_synthesis({"domain_id": "demo", "session_id": sid})
    assert out.get("domain_id") == "demo"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.ontology.synthesize"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_golden_queries_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_golden"
    rid = "run_golden"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.apps.evaluation.wiki_structured_query.run_golden_tests",
        lambda: {"status": "ok", "passed": 1},
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await wiki_mod.run_golden_tests()
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.golden_queries"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_ontology_golden_regression_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_reg"
    rid = "run_reg"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import wiki_ontology_patterns as pat_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.apps.evaluation.knowledge_validator.run_golden_query_regression",
        lambda **_k: {"pass_rate": 1.0},
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await pat_mod.run_golden_regression(collection="demo")
    assert out.get("pass_rate") == 1.0
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.ontology.golden_regression"
        for e in (evs or [])
    )
