"""default-path：fde.ask Session note（kickoff 286 夹具）。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_fde_ask_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "fde_ask_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde_ask as fa
    from core.harness.execution.session_events import get_events

    class _DR:
        PLATFORM_KB_DOMAIN = "kb"

        def classify(self, *_a, **_k):
            return "kb"

    monkeypatch.setattr("core.api.core_facade.DomainRouter", _DR)
    monkeypatch.setattr(
        "core.api.core_facade.GraphIndex.load",
        lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("no graph")),
    )
    monkeypatch.setattr(
        "core.api.core_facade.best_model_for_purpose",
        lambda *_a, **_k: "m1",
    )
    monkeypatch.setattr(
        "core.api.core_facade.sys_llm_generate",
        AsyncMock(return_value=SimpleNamespace(content="ok")),
    )
    monkeypatch.setattr(fa, "_sync_resolve", lambda *_a, **_k: "sys")

    req = fa.FdeAskRequest(question="q?", session_id=sid)
    out = await fa.fde_ask(req)
    assert out.get("answer") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.ask"
        for e in (evs or [])
    )
