"""default-path：wiki.ontology.domains.evolve Session note（kickoff 319 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_ontology_domain_evolve_no_vault_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ont-evolve-319"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(wiki_mod, "_discover_vault_path", lambda: "")
    out = await wiki_mod.evolve_ontology_domain(sid, vault_path="")
    assert "No vault" in str(out.get("message") or "")
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.ontology.domains.evolve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ontology_suggestions_generate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ont-sug-gen-319"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.harness.knowledge.knowledge_ontology.add_suggestions_from_patterns",
        lambda **_k: [{"status": "pending"}, {"status": "done"}],
    )
    out = await wiki_mod.generate_suggestions(collection=sid)
    assert out.get("status") == "generated"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.ontology.suggestions.generate"
        for e in (evs or [])
    )
