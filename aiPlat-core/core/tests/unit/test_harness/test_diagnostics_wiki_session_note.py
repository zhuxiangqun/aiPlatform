"""default-path：diagnostics / wiki sandbox / learning start 登记 note_external_resume。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_diagnostics_e2e_smoke_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ops_smoke"
    rid = "run_smoke_1"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import diagnostics as diag_mod
    from core.harness.execution.session_events import get_events

    result = SimpleNamespace(ok=True, payload={"ok": True}, http_status=200, error=None)
    harness = MagicMock()
    harness.execute = AsyncMock(return_value=result)
    monkeypatch.setattr(diag_mod, "get_harness", lambda: harness)
    monkeypatch.setattr(diag_mod, "new_prefixed_id", lambda _p: rid)
    monkeypatch.setattr(diag_mod, "_store", lambda: None)

    out = await diag_mod.run_e2e_smoke({"session_id": sid, "actor_id": "admin"})
    assert out.get("ok") is True
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "diagnostics.e2e_smoke"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_diagnostics_repair_goal_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_repair"
    rid = "run_repair"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import diagnostics as diag_mod
    from core.harness.execution.session_events import get_events

    goal = SimpleNamespace(
        goal_id="g1",
        auto_executable=True,
        title="fix",
        goal_type=SimpleNamespace(value="fix"),
    )
    gen = MagicMock()
    gen.generate = MagicMock(return_value=[goal])
    exe = MagicMock()
    exe.execute_goal = AsyncMock(return_value=True)
    monkeypatch.setattr(diag_mod, "_goal_execute_enabled", lambda: True)
    monkeypatch.setattr(
        "core.harness.optimization.goal_generator.get_goal_generator",
        lambda: gen,
    )
    monkeypatch.setattr(
        "core.harness.optimization.goal_executor.get_goal_executor",
        lambda: exe,
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await diag_mod.execute_repair_goal("g1")
    assert out.get("success") is True
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "diagnostics.repair_goal"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_pipeline_sandbox_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_sandbox"
    rid = "run_sandbox"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import wiki as wiki_mod
    from core.harness.execution.session_events import get_events

    report = SimpleNamespace(
        blocked=False,
        total_scenarios=2,
        passed=2,
        failed=0,
        summary="ok",
        scenarios=[],
    )
    monkeypatch.setattr(
        "core.harness.execution.pipeline_sandbox.run_sandbox_validation",
        AsyncMock(return_value=report),
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    req = SimpleNamespace(seed_params={}, scenario_count=2, session_id=sid)
    out = await wiki_mod.run_pipeline_sandbox(req)
    assert out.get("passed") == 2
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.pipeline_sandbox"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_learning_start_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_learn"
    rid = "run_learn"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import wiki_learning as wl_mod
    from core.harness.execution.session_events import get_events

    profile = SimpleNamespace(active_path_id=None, current_chapter_id=None)
    chapter = SimpleNamespace(
        chapter_id="ch1",
        to_dict=lambda: {"chapter_id": "ch1"},
    )
    monkeypatch.setattr(
        "core.apps.learning.learning_ontology.load_learner_profile",
        lambda *_a, **_k: profile,
    )
    monkeypatch.setattr(
        "core.apps.learning.learning_ontology.save_learner_profile",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.apps.learning.learning_paths.get_path",
        lambda *_a, **_k: [chapter],
    )
    monkeypatch.setattr(
        "core.apps.learning.learning_paths.get_chapter_body_sync",
        lambda *_a, **_k: "body",
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await wl_mod.start_learning_path("learner1", "path1")
    assert out.get("path_id") == "path1"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "wiki.learning.start"
        for e in (evs or [])
    )
