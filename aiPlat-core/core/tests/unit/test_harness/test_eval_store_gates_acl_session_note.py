"""default-path：eval.store.lock_v0 Session note（kickoff 307 夹具）。"""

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
async def test_eval_store_lock_v0_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    tid = "eval-v1-307"
    store.create_run(tid, tid, total_stages=1)

    _ensure_platform_on_path()
    from apps.eval.api import store_api as sa
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.eval_lock_v0",
        lambda **_k: {"ok": True, "locked": True, "tenant_id": tid},
    )
    out = await sa.lock_v0_api(body={"tenant_id": tid}, _auth="t")
    assert (out.get("data") or {}).get("ok") is True
    evs = get_events(tid, run_id=tid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "eval.store.lock_v0"
        for e in (evs or [])
    )
