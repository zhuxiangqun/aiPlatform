"""default-path：builder deploy/execute_skill/rebuild/rollback_prd/migration/release + marketplace install + team sources Session note。"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest


@pytest.mark.asyncio
async def test_builder_execute_skill_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "ex_sk_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)
    svc._projects = {pid: {"app_name": "demo"}}

    monkeypatch.setattr(
        "core.api.core_facade.resolve_media_handler_name",
        lambda *_a, **_k: "media",
    )
    monkeypatch.setattr(
        "core.api.core_facade.execute_media_skill",
        lambda *_a, **_k: {"ok": True},
    )

    async def _effects(*_a, **_k):
        return {}

    monkeypatch.setattr(svc, "_platform_effects_after_deterministic_skill", _effects)
    monkeypatch.setenv("AIPLAT_FACTORY_FORCE_AGENT_SKILL", "0")

    out = await svc.execute_skill(pid, "transcribe", {})
    assert out.get("ok") is True
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.execute_skill"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_builder_rollback_prd_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "rb_prd_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)
    svc._projects = {pid: {"confirmed_prd": {"title": "x"}}}
    svc._runs = {pid: {}}
    svc._sessions = {}
    monkeypatch.setattr(svc, "_save_projects", lambda: None)

    out = await svc.rollback_prd(pid)
    assert out.get("phase") == "dialogue"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.rollback_prd"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_builder_apply_migration_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "mig_ap_1"
    store.create_run(pid, pid, total_stages=1)

    from builder.builder_project_service import BuilderProjectService
    from core.harness.execution.session_events import get_events

    svc = BuilderProjectService.__new__(BuilderProjectService)
    svc._projects = {
        pid: {
            "pending_migrations": [{"id": "m1", "destructive": False}],
            "migrations": [],
        }
    }
    monkeypatch.setattr(svc, "_save_projects", lambda: None)

    out = await svc.apply_migration(pid, ["m1"], confirmed=True)
    assert out.get("status") == "ok"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.apply_migration"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_team_harness_sources_apply_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ths_1"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import builder as b_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.apply_configured_sources",
        lambda **_k: {"status": "ok"},
    )

    out = await b_mod.team_harness_sources_apply(
        {"session_id": sid, "dry_run": True}, _auth="t"
    )
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "builder.team_harness.sources_apply"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_marketplace_install_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    name = "mkt_sk_1"
    store.create_run(name, name, total_stages=1)

    from api.routers import skill_marketplace as sm
    from core.harness.execution.session_events import get_events

    src_dir = tmp_path / "skill_src"
    src_dir.mkdir()
    (src_dir / "SKILL.md").write_text("---\nname: mkt_sk_1\n---\nbody\n", encoding="utf-8")
    monkeypatch.setattr(sm, "SKILLS_HOME", str(tmp_path / "skills_home"))
    monkeypatch.setattr(sm, "_notify_registry", lambda *_a, **_k: None)

    out = await sm.install_skill(
        sm.InstallRequest(source=f"local+{src_dir}", skill_name=name),
        _auth="t",
    )
    assert out.get("status") == "installed"
    evs = get_events(name, run_id=name, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.skills.marketplace_install"
        for e in (evs or [])
    )


def test_builder_deploy_source_wired():
    from builder import builder_deploy_mixin as dm

    src = Path(dm.__file__).read_text(encoding="utf-8")
    assert 'source="builder.deploy_to_app"' in src


def test_builder_create_release_source_wired():
    from builder import builder_l2l5_mixin as mx

    src = Path(mx.__file__).read_text(encoding="utf-8")
    assert '"builder.create_release"' in src
    assert '"builder.rollback_migration"' in src
