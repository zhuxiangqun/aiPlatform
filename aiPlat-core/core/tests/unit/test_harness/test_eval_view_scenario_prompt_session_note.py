"""default-path：runs_eval/skill_eval/view/scenario/worksheet/ece/wake-stop/prompt upsert Session note。"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_runs_evaluate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "run_eval_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.eval.api import runs_eval as re_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(re_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(re_mod, "actor_from_http", lambda *_a, **_k: {})
    monkeypatch.setattr(
        "core.api.core_facade.runs_eval_submit",
        AsyncMock(return_value={"status": "ok"}),
    )
    out = await re_mod.submit_run_evaluation(rid, {}, MagicMock())
    assert out.get("status") == "ok"
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "eval.runs.evaluate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wake_agent_stop_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "wake-agent-stop"
    store.create_run(sid, sid, total_stages=1)

    from apps.eval.api import arena_wiring as aw
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(aw, "wake_agent_stop", AsyncMock(return_value="stopped"))
    out = await aw.stop_wake_agent()
    assert out.get("status") == "stopped"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "eval.wake_agent.stop"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_skill_eval_suggest_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "sk_sug_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.eval.api import skill_evals as se
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(se, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "core.api.core_facade.skill_eval_suggest",
        AsyncMock(return_value={"status": "ok"}),
    )
    out = await se.suggest_trigger_improvements(rid, {}, MagicMock())
    assert out.get("status") == "ok"
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "eval.skill_evals.suggest"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_view_upsert_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "view_dom_1"
    store.create_run(did, did, total_stages=1)

    from apps.ontology_editor.api import view_crud as vc
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(vc, "resolve_request_tenant", lambda *_a, **_k: "t1")
    monkeypatch.setattr(
        vc,
        "_cf",
        lambda: (None, None, lambda *_a, **_k: {"status": "ok"}, None),
    )
    out = await vc.upsert_view(
        did, {"role": "ops", "view": {"fields": []}}, MagicMock()
    )
    assert out.get("status") == "ok"
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "ontology_editor.view.upsert"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_worksheet_pack_generate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    tid = "eval-v1"
    store.create_run(tid, tid, total_stages=1)

    from apps.eval.api import store_api as sa
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.eval_worksheet_pack_generate",
        lambda **_k: {"ok": True},
    )
    out = await sa.post_worksheet_pack_generate({"tenant_id": tid}, _auth="x")
    assert out["data"].get("ok") is True
    evs = get_events(tid, run_id=tid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "eval.store.worksheet_pack_generate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ece_train_product_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "ece-train-product"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import confidence_calibration_routes as cc
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.compute_ece_from_samples_product",
        lambda *_a, **_k: {"ece": 0.1},
    )
    body = MagicMock()
    body.samples = [{"p": 0.9, "y": 1}]
    body.n_bins = 10
    body.high_threshold = 0.8
    out = await cc.compute_ece_from_samples_product_route(body)
    assert out.get("ece") == 0.1
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.confidence.ece_train_product"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_prompt_upsert_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    tid = "tpl_1"
    store.create_run(tid, tid, total_stages=1)

    from apps.prompt.api import prompt_templates as pt
    from core.harness.execution.session_events import get_events

    class _Store:
        async def get_prompt_template(self, **_k):
            return None

        async def upsert_prompt_template(self, **_k):
            return {"template_id": tid, "version": 1}

        async def update_prompt_template_metadata(self, **_k):
            return None

    monkeypatch.setattr(pt, "_store", lambda: _Store())
    monkeypatch.setattr(pt, "_new_change_id", lambda: "chg1")
    monkeypatch.setattr(pt, "_job_scheduler", lambda: None)
    monkeypatch.setattr(pt, "_record_changeset", AsyncMock())
    monkeypatch.setattr(pt, "governance_links", lambda **_k: {})
    req = MagicMock()
    req.template_id = tid
    req.name = "n"
    req.template = "hello"
    req.metadata = {}
    req.increment_version = True
    req.require_approval = False
    req.approval_request_id = None
    out = await pt.upsert_prompt_template(req, MagicMock())
    assert out.get("status") == "updated"
    evs = get_events(tid, run_id=tid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "prompt.templates.upsert"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_slo_product_evaluate_alerts_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "slo_dom_1"
    store.create_run(did, did, total_stages=1)

    from apps.fde.api import slo_routes as slo
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(slo, "_tenant_from", lambda *_a, **_k: "t1")
    monkeypatch.setattr(
        "core.api.core_facade.evaluate_knowledge_slo_alert_candidates_product",
        lambda *_a, **_k: {"status": "ok"},
    )
    req = MagicMock()
    req.json = AsyncMock(return_value={"tenant_id": "t1", "domain_id": did})
    out = await slo.slo_product_evaluate_alerts_route(req, x_aiplat_tenant_id="t1")
    assert out.get("status") == "ok"
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.slo.product.evaluate_alerts"
        for e in (evs or [])
    )
