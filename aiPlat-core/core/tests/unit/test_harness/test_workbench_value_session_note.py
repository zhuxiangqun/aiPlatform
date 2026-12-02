"""default-path：workbench.spec.create Session note（kickoff 304 夹具）。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest


@pytest.mark.asyncio
async def test_workbench_spec_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    spec_id = "SPEC_304"
    store.create_run(spec_id, spec_id, total_stages=1)

    from apps.workbench.api import workbench as wb
    from core.harness.execution.session_events import get_events

    class _SL:
        def create_draft(self, sid, content, created_by="developer", trigger_detail=""):
            return SimpleNamespace(
                spec_id=sid,
                version=1,
                status=SimpleNamespace(value="draft"),
            )

    monkeypatch.setattr(
        "core.api.core_facade.get_spec_lifecycle",
        lambda: _SL(),
    )
    out = await wb.create_spec(
        {"spec_id": spec_id, "content": {"agent_md": "demo"}, "created_by": "t"}
    )
    assert out.get("spec_id") == spec_id
    evs = get_events(spec_id, run_id=spec_id, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workbench.spec.create"
        for e in (evs or [])
    )
