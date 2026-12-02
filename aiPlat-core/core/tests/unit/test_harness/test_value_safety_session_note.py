"""default-path：safety.crisis_check Session note（kickoff 287 夹具）。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest


@pytest.mark.asyncio
async def test_safety_crisis_check_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "safety_crisis_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.value.api import safety as sf
    from core.harness.execution.session_events import get_events

    class _Det:
        def detect(self, *_a, **_k):
            return SimpleNamespace(to_dict=lambda: {"is_crisis": False, "severity": "none"})

    monkeypatch.setattr(
        "core.api.core_facade.get_crisis_detector",
        lambda: _Det(),
    )
    out = await sf.crisis_check({"text": "hello", "session_id": sid})
    assert out.get("severity") == "none"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "safety.crisis_check"
        for e in (evs or [])
    )
