"""default-path：autosmoke / prompt.app.run / skill_eval suite Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_autosmoke_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_autosmoke"
    rid = "job_smoke_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.misc.api import autosmoke as am_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(am_mod, "_store", lambda: MagicMock())
    monkeypatch.setattr(am_mod, "_job_scheduler", lambda: MagicMock())
    monkeypatch.setattr(am_mod, "_workspace_managers", lambda: (None, None, None))
    monkeypatch.setattr(
        am_mod,
        "mark_resource_pending",
        AsyncMock(),
    )
    monkeypatch.setattr(
        "core.api.core_facade.enqueue_autosmoke",
        AsyncMock(return_value={"job_id": rid}),
    )
    monkeypatch.setattr(am_mod, "actor_from_http", lambda *_a, **_k: {})
    monkeypatch.setattr(am_mod, "autosmoke_job_id", lambda *_a, **_k: rid)
    monkeypatch.setattr(am_mod, "ui_url", lambda p: p)

    http = SimpleNamespace()
    out = await am_mod.run_autosmoke(
        {
            "resource_type": "agent",
            "resource_id": "a1",
            "session_id": sid,
        },
        http,
    )
    assert out.get("job_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "autosmoke.run"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_skill_eval_suite_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_skill_eval"
    rid = "run_skill_eval"
    store.create_run(rid, sid, total_stages=1)

    from apps.eval.api import skill_evals as se_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(se_mod, "actor_from_http", lambda *_a, **_k: {})
    monkeypatch.setattr(se_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.api.core_facade.skill_eval_run_suite",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )

    http = SimpleNamespace()
    out = await se_mod.run_skill_eval_suite(
        "suite1", {"session_id": sid}, http
    )
    assert (out.get("data") or {}).get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "eval.skill_suite.run"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_prompt_app_run_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_prompt"
    rid = "run_prompt"
    store.create_run(rid, sid, total_stages=1)

    from apps.prompt.api import prompt_app as pa_mod
    from core.harness.execution.session_events import get_events

    store_mock = MagicMock()
    store_mock.get_prompt_app_template = AsyncMock(
        return_value={"system_prompt": "s", "user_prompt": "u"}
    )
    monkeypatch.setattr(pa_mod, "_store", lambda: store_mock)
    monkeypatch.setattr(
        "core.api.core_facade.best_model_for_purpose",
        lambda *_a, **_k: "m1",
    )
    monkeypatch.setattr(
        "core.api.core_facade.create_selected_adapter",
        lambda **_k: MagicMock(),
    )
    monkeypatch.setattr(
        pa_mod,
        "sys_llm_generate",
        AsyncMock(return_value=SimpleNamespace(content="hi")),
    )

    req = SimpleNamespace(
        instance_id=None,
        template_id="t1",
        variables={},
        model=None,
        session_id=sid,
    )
    out = await pa_mod.run_prompt(req)
    assert "output" in out
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "prompt.app.run"
        for e in (evs or [])
    )
