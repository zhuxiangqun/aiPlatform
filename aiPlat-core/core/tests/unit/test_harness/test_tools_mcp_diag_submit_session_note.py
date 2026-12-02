"""default-path：tools/mcp/packages submit · diagrams · capability rescan · loop triggers Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


@pytest.mark.asyncio
async def test_tools_submit_for_review_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    name = "tool_submit_1"
    store.create_run(name, name, total_stages=1)

    from core.api.routers import tools as tools_mod
    from core.harness.execution.session_events import get_events

    tool = SimpleNamespace(_config=SimpleNamespace(metadata={"provenance": {}}))
    monkeypatch.setattr(
        "core.apps.tools.base.get_tool_registry",
        lambda: SimpleNamespace(get=lambda *_a, **_k: tool),
    )
    monkeypatch.setattr(
        "core.apps.tools.lifecycle.get_tool_status",
        lambda *_a, **_k: "draft",
    )
    monkeypatch.setattr(
        "core.apps.tools.lifecycle.set_tool_status",
        lambda *_a, **_k: "ready",
    )
    out = await tools_mod.submit_tool_for_review(name)
    assert out.get("status") == "ok"
    evs = get_events(name, run_id=name, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "tools.submit_for_review"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_diagrams_generate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "diag_gen_1"
    store.create_run(did, did, total_stages=1)

    from core.api.routers import diagrams as diagrams_mod
    from core.harness.execution.session_events import get_events

    async def _gen(*_a, **_k):
        return "<mxfile/>"

    monkeypatch.setattr(
        "core.harness.syscalls.drawio_gen.generate_diagram",
        _gen,
    )
    monkeypatch.setattr(
        "core.harness.syscalls.drawio_gen.save_diagram",
        lambda *_a, **_k: did,
    )
    monkeypatch.setattr(
        "core.harness.syscalls.drawio_gen.load_diagram",
        lambda *_a, **_k: None,
    )
    req = SimpleNamespace(description="box", modify_id="")
    out = await diagrams_mod.generate_diagram_api(req)
    assert out.get("diagram_id") == did
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "diagrams.generate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_capability_rescan_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "capability-rescan"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import capability_admin as ca
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        ca.subprocess,
        "run",
        lambda *_a, **_k: SimpleNamespace(stdout="ok", stderr=""),
    )
    out = await ca.trigger_rescan()
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "capability_admin.rescan"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_loop_trigger_register_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    tid = "loop_trig_1"
    store.create_run(tid, tid, total_stages=1)

    from core.api.routers import wiki_loop_triggers as wlt
    from core.harness.execution.session_events import get_events

    class _T:
        trigger_id = tid

        def to_dict(self):
            return {"trigger_id": tid}

    monkeypatch.setattr(
        "core.harness.execution.event_loop.register_trigger",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.harness.execution.event_loop.Trigger",
        lambda **_k: _T(),
    )
    req = SimpleNamespace(
        trigger_id=tid,
        mode="cron",
        scene_id="s1",
        cron_expression="0 6 * * *",
        webhook_pattern="",
        params={},
    )
    out = await wlt.register_loop_trigger(req)
    assert out.get("status") == "ok"
    evs = get_events(tid, run_id=tid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.loop_triggers.register"
        for e in (evs or [])
    )
