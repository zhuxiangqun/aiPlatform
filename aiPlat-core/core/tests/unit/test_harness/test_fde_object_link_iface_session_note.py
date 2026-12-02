"""default-path：fde.object_sets.where_expr Session note（kickoff 312 夹具）。"""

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
async def test_object_set_where_expr_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "os-where-312"
    store.create_run(sid, sid, total_stages=1)

    _ensure_platform_on_path()
    from apps.fde.api.object_set_routes import (
        WhereExprProductBody,
        object_set_where_expr_product_route,
    )
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.evaluate_object_set_where_expr_product",
        lambda *_a, **_k: {"ok": True, "matched": False},
    )
    out = await object_set_where_expr_product_route(
        WhereExprProductBody(item={"session_id": sid, "id": "item-1"}, filter={})
    )
    assert out.get("ok") is True
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.object_sets.where_expr"
        for e in (evs or [])
    )
