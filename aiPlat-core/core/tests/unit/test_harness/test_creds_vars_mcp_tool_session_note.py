"""default-path：credentials/variables create · learning profile · tool reload Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


@pytest.mark.asyncio
async def test_credentials_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "cred_1700000000000"
    store.create_run(sid, sid, total_stages=1)

    from core.api.routers import credentials as cred
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(cred, "_load", lambda: [])
    monkeypatch.setattr(cred, "_save", lambda *_a, **_k: None)
    monkeypatch.setattr(cred, "_mask_item", lambda c: {**c, "key": "***"})
    monkeypatch.setattr(cred.time, "time", lambda: 1700000000.0)
    monkeypatch.setattr(
        cred.time,
        "strftime",
        lambda *_a, **_k: "2026-01-01T00:00:00",
    )
    body = SimpleNamespace(
        name="n1", key="secret", provider="p", tool_name="t"
    )
    out = await cred.create_credential(body)
    assert out.get("id") == sid
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "credentials.create"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_variables_create_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    # create_run with predictable id after patching time
    monkeypatch.setattr(
        "core.api.routers.variables.time.time",
        lambda: 1700000001.0,
    )
    monkeypatch.setattr(
        "core.api.routers.variables.time.strftime",
        lambda *_a, **_k: "2026-01-01T00:00:00",
    )
    from core.api.routers import variables as var_mod
    from core.harness.execution.session_events import get_events

    vid = "var_1700000001000"
    store.create_run(vid, vid, total_stages=1)
    monkeypatch.setattr(var_mod, "_load", lambda: [])
    monkeypatch.setattr(var_mod, "_save", lambda *_a, **_k: None)
    body = SimpleNamespace(name="v1", value="x", scope="global", description="")
    out = await var_mod.create_variable(body)
    assert out.get("id") == vid
    evs = get_events(vid, run_id=vid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "variables.create"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_learning_profile_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    lid = "learner_1"
    store.create_run(lid, lid, total_stages=1)

    from core.api.routers import wiki_learning as wl
    from core.harness.execution.session_events import get_events

    class _Profile:
        created_at = ""

        def to_dict(self):
            return {"learner_id": lid}

    monkeypatch.setattr(
        "core.apps.learning.learning_ontology.load_learner_profile",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.apps.learning.learning_ontology.LearnerProfile",
        lambda **_k: _Profile(),
    )
    monkeypatch.setattr(
        "core.apps.learning.learning_ontology.TargetRole",
        lambda x: x,
    )
    monkeypatch.setattr(
        "core.apps.learning.learning_ontology.CurrentLevel",
        lambda x: x,
    )
    monkeypatch.setattr(
        "core.apps.learning.learning_ontology.save_learner_profile",
        lambda *_a, **_k: None,
    )
    req = SimpleNamespace(
        learner_id=lid,
        current_level="beginner",
        target_role="dev",
        weekly_hours=5,
        prior_knowledge=[],
        interests=[],
        goals=[],
    )
    out = await wl.create_learner_profile(req)
    assert out.get("status") == "ok"
    evs = get_events(lid, run_id=lid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "wiki.learning.profile.save"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_workspace_tool_reload_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    name = "tool_reload_1"
    store.create_run(name, name, total_stages=1)

    tool_path = tmp_path / f"{name}.py"
    tool_path.write_text(
        "TOOL_DEF={'name':'%s','description':'','parameters':{},'execute':lambda **k: None}\n"
        % name,
        encoding="utf-8",
    )

    from core.api.routers import workspace_tools as wt
    from core.harness.execution.session_events import get_events

    tool = SimpleNamespace(
        _config=SimpleNamespace(
            metadata={"provenance": {"scope": "workspace", "tool_path": str(tool_path)}}
        )
    )

    class _Reg:
        def get(self, *_a, **_k):
            return tool

        def unregister(self, *_a, **_k):
            return None

        def register(self, *_a, **_k):
            return None

    monkeypatch.setattr(
        "core.apps.tools.base.get_tool_registry",
        lambda: _Reg(),
    )
    monkeypatch.setattr(wt, "_read_manifest_provenance", lambda *_a, **_k: {})
    out = await wt.reload_workspace_tool(name)
    assert out.get("status") == "reloaded"
    evs = get_events(name, run_id=name, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "workspace.tools.reload"
        for e in (evs or [])
    )
