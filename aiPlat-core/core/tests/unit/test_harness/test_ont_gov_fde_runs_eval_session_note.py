"""default-path：ontology governance / FDE preflight / runs_eval Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_ontology_run_cycle_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "sess_ont_cycle"
    rid = "cycle_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.ontology_editor.api import governance_crud as gov_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(gov_mod, "resolve_request_tenant", lambda *_a, **_k: "t1")
    result = SimpleNamespace(
        cycle_id=rid,
        domain_id="d1",
        overall_health=80,
        health_level="ok",
        recommendations=[],
        step_results=[],
    )
    monkeypatch.setattr(
        "core.api.core_facade.run_cycle",
        AsyncMock(return_value=result),
    )

    http = MagicMock()
    out = await gov_mod.run_cycle(
        {"domain_id": "d1", "session_id": sid}, http
    )
    assert out.get("cycle_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "ontology.governance.run_cycle"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_fde_security_preflight_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "run_sec_1"
    rid = "run_sec_1"
    store.create_run(rid, sid, total_stages=1)

    from apps.fde.api import fde_phase4 as p4_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.run_security_review_dry",
        lambda **_k: {"status": "ok", "phase": "B"},
    )
    monkeypatch.setattr(
        "core.api.core_facade.save_fde_security_preflight_run",
        lambda **_k: {"run_id": rid},
    )

    req = p4_mod.SecurityPreflightRequest()
    out = await p4_mod.run_security_preflight(req)
    assert (out.get("run") or {}).get("run_id") == rid
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.security_preflight.run"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_runs_eval_auto_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "run_eval_auto"
    rid = "run_eval_auto"
    store.create_run(rid, sid, total_stages=1)

    from apps.eval.api import runs_eval as re_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(re_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.api.core_facade.runs_eval_auto",
        AsyncMock(return_value={"ok": True, "run_id": rid}),
    )

    http = MagicMock()
    http.query_params = MagicMock()
    http.query_params.get = lambda *_a, **_k: None
    out = await re_mod.auto_evaluate_run(rid, http)
    assert out.get("ok") is True
    evs = get_events(sid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "eval.runs.auto"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_fde_manual_start_delivery_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs
    import time as time_mod

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "session_AcmeCo_1700000000"
    store.create_run(sid, sid, total_stages=1)
    monkeypatch.setattr(time_mod, "time", lambda: 1700000000)

    from apps.fde.api import fde_manuals as man_mod
    from core.harness.execution.session_events import get_events

    manual = (
        "| 行业 | 制造 |\n"
        "| 客户 | AcmeCo |\n"
        "| 痛点 | a,b |\n"
    )
    path = tmp_path / "manual.md"
    path.write_text(manual, encoding="utf-8")
    monkeypatch.setattr(man_mod, "_get_manual_path", lambda *_a, **_k: str(path))
    monkeypatch.setattr(man_mod.os.path, "exists", lambda *_a, **_k: True)

    class _FD:
        def add_entity(self, *_a, **_k):
            return None

        def add_relation(self, *_a, **_k):
            return None

    monkeypatch.setattr(
        "core.api.core_facade.GraphIndex",
        SimpleNamespace(load=lambda *_a, **_k: _FD()),
    )
    monkeypatch.setattr(man_mod, "fde_graph_domain", lambda: "d")
    monkeypatch.setattr(man_mod, "fde_graph_tenant", lambda: "t")

    out = await man_mod.fde_manual_start_delivery("proj1")
    assert out.get("session_id") == sid
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.manuals.start_delivery"
        for e in (evs or [])
    )
