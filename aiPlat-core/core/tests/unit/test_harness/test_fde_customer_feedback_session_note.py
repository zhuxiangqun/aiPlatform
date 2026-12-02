"""default-path：fde.customers.create Session note（kickoff 308 夹具）。"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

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
async def test_fde_customer_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    ns = "cust-308"
    store.create_run(ns, ns, total_stages=1)

    _ensure_platform_on_path()
    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _PM:
        def get(self, *_a, **_k):
            return None

        def create(self, **_k):
            return SimpleNamespace(
                name="Demo",
                namespace=ns,
                description="",
                default=False,
            )

    monkeypatch.setattr(
        "core.api.core_facade.get_profile_manager",
        lambda: _PM(),
    )
    out = await fde_mod.create_customer(
        {"name": "Demo", "namespace": ns, "industry": "it"}
    )
    assert out.get("status") == "ok"
    evs = get_events(ns, run_id=ns, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.customers.create"
        for e in (evs or [])
    )
