"""default-path：prompt.app.template_create Session note（kickoff 305 夹具）。"""

from __future__ import annotations

import pytest
from core.schemas_prompt_app import PromptAppTemplateCreate


@pytest.mark.asyncio
async def test_prompt_app_template_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    tid = "TPL_305"
    store.create_run(tid, tid, total_stages=1)

    from apps.prompt.api import prompt_app as pa
    from core.harness.execution.session_events import get_events

    class _Store:
        async def upsert_prompt_app_template(self, **_k):
            return {"status": "ok", "template_id": tid}

    async def _noop_changeset(*_a, **_k):
        return None

    monkeypatch.setattr(pa, "_store", lambda: _Store())
    monkeypatch.setattr(pa, "_record_changeset", _noop_changeset)
    monkeypatch.setattr(pa, "_verify_template_signature", lambda *_a, **_k: True)

    req = PromptAppTemplateCreate(
        template_id=tid,
        name="Demo",
        category="c",
        tags=[],
        system_prompt="",
        user_prompt="hi",
        assistant_prompt="",
        variables=[],
    )
    out = await pa.create_template(req)
    assert out.get("template_id") == tid or out.get("status") == "ok"
    evs = get_events(tid, run_id=tid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "prompt.app.template_create"
        for e in (evs or [])
    )
