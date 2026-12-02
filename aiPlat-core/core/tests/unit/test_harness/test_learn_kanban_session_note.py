"""default-path：fde.heal Session note（kickoff 285 夹具）。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_fde_heal_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "fde-heal"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde_maintenance as fm
    from core.harness.execution.session_events import get_events

    class _Diag:
        def diagnose(self):
            return {"overall_health": "ok", "overall_confidence": 1.0}

    class _Heal:
        def auto_heal(self, *_a, **_k):
            return {"actions": []}

    monkeypatch.setattr(
        "core.api.core_facade.SystemDiagnostician",
        _Diag,
    )
    monkeypatch.setattr(
        "core.api.core_facade.SystemHealer",
        _Heal,
    )
    out = await fm.fde_heal()
    assert out.get("diagnosis_health") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.heal"
        for e in (evs or [])
    )
