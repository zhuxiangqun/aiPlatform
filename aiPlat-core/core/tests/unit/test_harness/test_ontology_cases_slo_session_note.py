"""default-path：fde.ontology.cases.create Session note（kickoff 303 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_ontology_case_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    case_id = "CASE_303"
    store.create_run(case_id, case_id, total_stages=1)

    from apps.fde.api import action_routes as ar
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.record_ontology_case",
        lambda *a, **k: {"status": "ok", "case_id": case_id},
    )
    out = await ar.ontology_record_case(
        {
            "domain_id": "it-ops",
            "title": "demo",
            "summary": "demo case",
            "outcome": "success",
        }
    )
    assert out.get("case_id") == case_id
    evs = get_events(case_id, run_id=case_id, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.ontology.cases.create"
        for e in (evs or [])
    )
