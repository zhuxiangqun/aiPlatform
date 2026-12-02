"""default-path：fde.delivery.link_builder Session note（kickoff 310 夹具）。"""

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
async def test_fde_delivery_link_builder_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "deliv-310"
    store.create_run(sid, sid, total_stages=1)

    _ensure_platform_on_path()
    from apps.fde.api import fde_delivery_pipeline as dp
    from apps.fde.api.fde_delivery_pipeline import LinkBuilderRequest
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.link_fde_delivery_builder_project",
        lambda *_a, **_k: None,
    )

    async def _obs(session_id: str, project_id: str):
        return {"data": {"session_id": session_id, "builder_project_id": project_id}}

    monkeypatch.setattr(dp, "_observe_builder", _obs)

    out = await dp.link_builder(
        sid, LinkBuilderRequest(builder_project_id="proj-310")
    )
    assert (out.get("data") or {}).get("session_id") == sid
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.delivery.link_builder"
        for e in (evs or [])
    )
