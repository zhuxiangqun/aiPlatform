"""default-path：org.goals.run / org.rehearsals.start / prompt_eval.run Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_org_goal_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_org_goal"
    rid = "run_org_goal"
    store.create_run(rid, sid, total_stages=1)

    from apps.org.api import routes as org_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.org_authorize_console_run",
        lambda **_k: {"ok": True, "domain_id": "it-ops"},
    )
    monkeypatch.setattr(
        "core.api.core_facade.org_run_goal",
        lambda *_a, **_k: {"status": "ok", "run": {"run_id": rid}},
    )
    monkeypatch.setattr(
        org_mod,
        "resolve_request_role",
        lambda *_a, **_k: "admin",
    )

    http = MagicMock()
    out = await org_mod.org_goal_run(
        "g1", http, {"session_id": sid, "domain_id": "it-ops"}
    )
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "org.goals.run"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_org_rehearsal_start_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_org_reh"
    rid = "reh_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.org.api import routes as org_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        org_mod,
        "resolve_request_role",
        lambda *_a, **_k: "admin",
    )
    monkeypatch.setattr(
        "core.api.core_facade.org_sandbox_rehearsal_start",
        AsyncMock(return_value={"ok": True, "rehearsal_id": rid}),
    )

    http = MagicMock()
    out = await org_mod.org_rehearsal_start_route(
        http, {"session_id": sid, "domain_id": "it-ops", "roles": []}
    )
    assert out.get("ok") is True
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "org.rehearsals.start"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_prompt_eval_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "run_peval_1"
    rid = "run_peval_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.eval.api import prompt_eval as pe_mod
    from core.harness.execution.session_events import get_events
    from core.schemas_prompt_app import PromptEvalRunCreate

    monkeypatch.setattr(
        "core.api.core_facade.prompt_eval_start_run",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )

    req = PromptEvalRunCreate(
        template_id="t1", version_a="a", version_b="b"
    )
    out = await pe_mod.create_eval_run(req)
    assert out.get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "eval.prompt_eval.run"
        for e in (evs or [])
    )
