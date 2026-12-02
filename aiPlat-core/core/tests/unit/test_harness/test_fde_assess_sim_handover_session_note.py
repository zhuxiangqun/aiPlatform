"""default-path：fde.partners.select Session note（kickoff 309 夹具）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest


def _ensure_platform_on_path() -> None:
    """Unit 夹具可直接 import apps.*（不依赖调用方 PYTHONPATH）。"""
    here = Path(__file__).resolve()
    for p in here.parents:
        platform = p / "aiPlat-platform"
        if platform.is_dir() and (platform / "apps").is_dir():
            sp = str(platform)
            if sp not in sys.path:
                sys.path.insert(0, sp)
            return


@pytest.mark.asyncio
async def test_fde_partners_select_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    aid = "agent-309"
    store.create_run(aid, aid, total_stages=1)

    _ensure_platform_on_path()
    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _Sel:
        async def select(self, *_a, **_k):
            return ["p1", "p2"]

    monkeypatch.setattr(
        "core.api.core_facade.PartnerSelector",
        lambda: _Sel(),
    )
    out = await fde_mod.select_partners(
        {"agent_id": aid, "candidates": ["p1", "p2"], "mode": "capability"}
    )
    assert out.get("agent_id") == aid
    evs = get_events(aid, run_id=aid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.partners.select"
        for e in (evs or [])
    )
