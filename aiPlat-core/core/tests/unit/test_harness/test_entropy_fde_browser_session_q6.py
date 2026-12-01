"""default-path：entropy Session note + Q6 diagnostics registry peel；FDE/browser Session。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_entropy_eval_generate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_entropy_eval"
    rid = "run_entropy_eval"
    store.create_run(rid, sid, total_stages=1)

    from core.api.routers import entropy as ent_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.generate_agent_eval",
        AsyncMock(return_value={"found": True, "agent_id": "a1"}),
    )
    monkeypatch.setattr(
        "core.harness.utils.execute_session.mint_execute_session_id",
        lambda **_k: sid,
    )

    out = await ent_mod.generate_eval_for_agent("a1", force=False)
    assert out.get("found") is True
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "entropy.eval.generate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_diagnostics_legacy_health_via_facade(monkeypatch):
    from core.api.routers import diagnostics as diag_mod

    monkeypatch.setenv("AIPLAT_DIAG_LEGACY_EXEC", "1")
    monkeypatch.setattr(
        "core.api.facades.security_facade.get_exec_backend",
        AsyncMock(return_value="infra"),
    )
    monkeypatch.setattr(
        "core.api.core_facade.get_infra_exec_health",
        lambda: {"ok": True},
    )
    monkeypatch.setattr(
        "core.api.facades.security_facade.healthcheck_legacy_exec_backends",
        AsyncMock(return_value={"backends": [{"id": "local"}]}),
    )

    out = await diag_mod.diagnostics_exec_backends()
    assert out.get("current_backend") == "infra"
    assert out.get("legacy_drivers", {}).get("backends")


@pytest.mark.asyncio
async def test_fde_delivery_start_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_fde_del"
    rid = "run_fde_del"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import fde_delivery_pipeline as fde_mod
    from apps.fde.api.fde_delivery_pipeline import StartDeliveryPipelineRequest
    from core.harness.execution.session_events import get_events

    class _DR:
        def require_known_domain(self, *_a, **_k):
            return None

    monkeypatch.setattr(
        "core.api.core_facade.DomainRouter",
        lambda: _DR(),
    )
    monkeypatch.setattr(
        "core.api.core_facade.start_fde_delivery_session",
        lambda **_k: {"session_id": sid, "builder_project_id": ""},
    )

    out = await fde_mod.start_delivery_pipeline(
        StartDeliveryPipelineRequest(domain_id="", customer_name="c")
    )
    assert out.get("session_id") == sid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.delivery.start"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_browser_test_start_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_browser"
    rid = "run_browser"
    store.create_run(rid, sid, total_stages=1)

    from apps.misc.api import browser_test as bt_mod
    from core.harness.execution.session_events import get_events

    class _Engine:
        async def run(self):
            return None

    monkeypatch.setattr(
        "core.apps.tools.browser_test_engine.BrowserTestEngine",
        lambda _cfg: _Engine(),
    )
    monkeypatch.setattr(
        "core.apps.tools.browser_test_engine.Account",
        lambda **kw: MagicMock(**kw),
    )
    monkeypatch.setattr(
        "core.apps.tools.browser_test_engine.TestConfig",
        lambda **kw: MagicMock(**kw),
    )
    monkeypatch.setattr(bt_mod, "register_engine", lambda *_a, **_k: None)
    # avoid real task race
    monkeypatch.setattr(
        "asyncio.create_task",
        lambda *_a, **_k: MagicMock(done=lambda: True),
    )

    with bt_mod._lock:
        bt_mod._active_task = None

    out = await bt_mod.start_test(
        {"base_url": "https://example.test", "session_id": sid, "accounts": []}
    )
    assert out.get("ok") is True
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "browser.test.start"
        for e in (evs or [])
    )
