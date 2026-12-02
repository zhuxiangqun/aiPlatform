"""default-path：ontology domain.create Session note（kickoff 302 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_ontology_domain_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    domain_id = "dom_demo_302"
    store.create_run(domain_id, domain_id, total_stages=1)

    from apps.ontology_editor.api import domain_crud as dc
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.create_ontology_domain",
        lambda **_k: {"status": "ok", "domain_id": domain_id},
    )
    out = await dc.create_domain(
        {"id": domain_id, "name": "Demo Domain", "namespace": "ns"}
    )
    assert out.get("status") == "ok" or out.get("domain_id") == domain_id
    evs = get_events(domain_id, run_id=domain_id, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "ontology_editor.domain.create"
        for e in (evs or [])
    )
