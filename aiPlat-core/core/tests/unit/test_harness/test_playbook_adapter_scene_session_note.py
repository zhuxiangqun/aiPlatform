"""default-path：playbook export · adapters enable · wiki scene instantiate · writeback Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_playbook_export_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "pb_export_1"
    store.create_run(pid, pid, total_stages=1)

    from core.api.routers import playbook as pb
    from core.harness.execution.session_events import get_events

    class _Manifest:
        def validate(self):
            return []

        def to_dict(self):
            return {"id": pid}

    monkeypatch.setattr(pb, "PlaybookManifest", lambda **_k: _Manifest())
    monkeypatch.setattr(pb, "pack_playbook", AsyncMock(return_value="/tmp/x.aipb"))
    out = await pb.export_playbook_core(id=pid, name="n1", industry="general", version="1.0.0")
    assert out.get("status") == "exported"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "playbook.export"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_adapters_enable_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    aid = "adapter_1"
    store.create_run(aid, aid, total_stages=1)

    from core.api.routers import adapters as ad
    from core.harness.execution.session_events import get_events

    class _AM:
        async def enable_adapter(self, *_a, **_k):
            return True

    monkeypatch.setattr(ad, "_am", lambda *_a, **_k: _AM())
    monkeypatch.setattr(ad, "_record_changeset", AsyncMock())
    out = await ad.enable_adapter(aid, rt=None)
    assert out.get("status") == "enabled"
    evs = get_events(aid, run_id=aid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "adapters.enable"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_scene_instantiate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "scene_1"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import wiki_scenes as ws
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.apps.evaluation.scene_model.instantiate_scene",
        lambda *_a, **_k: {"stages": [{"id": "s1"}]},
    )
    out = await ws.instantiate_scene_model(sid, params={}, collection="default")
    assert out.get("stage_count") == 1
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.scenes.instantiate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_writeback_register_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    ep = "https://example.test/hook"
    store.create_run(ep, ep, total_stages=1)

    from core.api.routers import wiki_writeback as ww
    from core.harness.execution.session_events import get_events

    class _Target:
        pass

    class _Cfg:
        def to_dict(self):
            return {"target_endpoint": ep}

    monkeypatch.setattr(
        "core.apps.evaluation.knowledge_writeback.WriteBackTarget",
        lambda *_a, **_k: _Target(),
    )
    monkeypatch.setattr(
        "core.apps.evaluation.knowledge_writeback.WriteBackConfig",
        lambda **_k: _Cfg(),
    )
    monkeypatch.setattr(
        "core.apps.evaluation.knowledge_writeback.register_writeback",
        lambda *_a, **_k: None,
    )
    req = SimpleNamespace(
        target_type="rest_webhook",
        target_endpoint=ep,
        trigger_actions=["create"],
        field_mapping={},
        auth={},
    )
    out = await ww.register_writeback_endpoint(req, collection="default")
    assert out.get("status") == "ok"
    evs = get_events(ep, run_id=ep, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.writebacks.register"
        for e in (evs or [])
    )
