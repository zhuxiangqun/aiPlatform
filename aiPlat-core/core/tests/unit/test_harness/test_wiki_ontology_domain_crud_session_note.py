"""default-path：wiki.ontology.domains.create Session note（kickoff 318 夹具）。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest


@pytest.mark.asyncio
async def test_ontology_domain_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    (tmp_path / "ontologies").mkdir(parents=True, exist_ok=True)

    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ont-dom-318"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(wiki_mod, "_write_domain_yaml", lambda *_a, **_k: None)

    class _FakeRouter:
        def register_domain(self, *_a, **_k):
            return None

    monkeypatch.setattr(
        "core.api.core_facade.DomainRouter",
        _FakeRouter,
    )

    req = SimpleNamespace(
        id=sid,
        name="t318",
        namespace="",
        description="kickoff 318",
        version="1.0",
    )
    out = await wiki_mod.create_ontology_domain(req)
    assert out.get("status") == "created"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.ontology.domains.create"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ontology_property_delete_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    ont = tmp_path / "ontologies"
    ont.mkdir(parents=True, exist_ok=True)
    (ont / "prop-del-318.yaml").write_text(
        "name: t\nobject_properties:\n  - name: p1\n    label: P1\n",
        encoding="utf-8",
    )

    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "prop-del-318"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(wiki_mod, "_write_domain_yaml", lambda *_a, **_k: None)
    out = await wiki_mod.delete_ontology_property(sid, "p1")
    assert out.get("status") == "deleted"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.ontology.domains.properties.delete"
        for e in (evs or [])
    )
