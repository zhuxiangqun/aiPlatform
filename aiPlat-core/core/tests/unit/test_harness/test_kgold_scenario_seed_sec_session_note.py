"""default-path：knowledge-gold / scenario / seed-authority / code-intel Session note。"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_knowledge_gold_pipeline_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "kgold_pipe_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import knowledge_gold_eval_routes as kg_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.run_knowledge_gold_eval_pipeline",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )

    body = kg_mod.GoldPipelineBody(judge_mode="exact")
    out = await kg_mod.run_knowledge_gold_eval_pipeline_route(
        body=body, tenant_id="t1"
    )
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.knowledge_gold.pipeline"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_knowledge_gold_suite_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "kgold_suite_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import knowledge_gold_eval_routes as kg_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.run_knowledge_gold_eval_suite",
        AsyncMock(return_value={"run_id": rid, "ok": True}),
    )

    out = await kg_mod.run_knowledge_gold_eval_suite_route()
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.knowledge_gold.suite"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_scenario_simulate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "scen_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import scenario_routes as sc_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.simulate_knowledge_scenario_change",
        lambda **_k: {"status": "ok", "run_id": sid},
    )

    body = sc_mod.ScenarioChangeBody(action="add", target="x")
    out = await sc_mod.simulate_scenario_route(
        scenario_id=sid, body=body, tenant_id="t1"
    )
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.scenarios.simulate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_seed_authority_apply_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "seed_auth_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import object_type_publish_routes as ot_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.apply_published_seed_authority",
        lambda **_k: {"status": "ok", "run_id": rid},
    )

    body = ot_mod.ObjectTypeSeedAuthorityBody(
        tenant_id="t1", seed_path="/tmp/seed.yaml", write=False
    )
    out = await ot_mod.apply_published_seed_authority_route(body=body)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.object_types.seed_authority.apply"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_seed_authority_product_apply_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "seed_auth_p_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.fde.api import object_type_publish_routes as ot_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.apply_published_seed_authority_product",
        lambda **_k: {"status": "ok", "run_id": rid},
    )

    body = ot_mod.ObjectTypeSeedAuthorityProductBody(tenant_id="t1", write=False)
    out = await ot_mod.apply_published_seed_authority_product_route(body=body)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.object_types.seed_authority_product.apply"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_security_plan_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "sec_plan_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.misc.api import code_intel as ci_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.run_security_plan",
        lambda **_k: {"run_id": rid, "paths": []},
    )

    out = await ci_mod.security_plan_run(force=False, max_paths=4, rt=None)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "misc.code_intel.security_plan"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_security_review_dry_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "sec_dry_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.misc.api import code_intel as ci_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.run_security_review_dry",
        lambda **_k: {"run_id": rid, "ok": True},
    )

    out = await ci_mod.security_review_dry_run(force=False, max_paths=4, rt=None)
    assert out.get("run_id") == rid
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "misc.code_intel.security_review_dry"
        for e in (evs or [])
    )
