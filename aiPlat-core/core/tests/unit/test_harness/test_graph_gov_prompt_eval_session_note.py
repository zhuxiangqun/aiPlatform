"""default-path：fde.graph.entities.create Session note（kickoff 306 夹具）。"""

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
async def test_graph_entity_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    eid = "IO-DEMO-30601"
    store.create_run(eid, eid, total_stages=1)

    _ensure_platform_on_path()
    from apps.fde.api import action_routes as ar
    from core.harness.execution.session_events import get_events

    class _G:
        def add_entity(self, *_a, **_k):
            return None

        def add_entity_property(self, *_a, **_k):
            return None

        def save(self):
            return None

    monkeypatch.setattr(
        "core.api.core_facade.GraphIndex",
        SimpleNamespace(
            _loaded_instances={},
            load=lambda *_a, **_k: _G(),
        ),
    )
    monkeypatch.setattr(ar, "fde_graph_tenant", lambda: "t1")

    out = await ar.create_graph_entity(
        {
            "domain_id": "lock-service",
            "entity_id": eid,
            "name": "demo",
            "class_name": "安装工单",
            "state": "pending",
            "with_technician": False,
        }
    )
    assert out.get("entity_id") == eid
    assert out.get("status") == "created"
    evs = get_events(eid, run_id=eid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.graph.entities.create"
        for e in (evs or [])
    )
