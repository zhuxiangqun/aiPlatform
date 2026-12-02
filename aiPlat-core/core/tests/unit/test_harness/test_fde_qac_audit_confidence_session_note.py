"""default-path：fde.query_abstain_citations.enforce Session note（kickoff 311 夹具）。"""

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
async def test_qac_enforce_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "qac-enforce"
    store.create_run(sid, sid, total_stages=1)

    _ensure_platform_on_path()
    from apps.fde.api import query_abstain_citations_routes as qac
    from apps.fde.api.query_abstain_citations_routes import EnforceBody
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.enforce_query_abstain_citations",
        lambda **_k: {"ok": True, "abstain": False},
    )
    out = await qac.enforce_query_abstain_citations_route(
        EnforceBody(response={"hits": []}, require_citations_on_hit=True)
    )
    assert out.get("ok") is True
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.query_abstain_citations.enforce"
        for e in (evs or [])
    )
