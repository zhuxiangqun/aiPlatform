"""default-path：delivery-plan/sdk/manual/source-policy/gold/playbook/rollout/wiki-product/upsert-state Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_delivery_plan_generate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    ns = "cust_ns_1"
    store.create_run(ns, ns, total_stages=1)

    from apps.fde.api import fde_delivery_plan as dp_mod
    from core.harness.execution.session_events import get_events

    async def _gen(**_k):
        return {"plan_id": "p1", "customer_namespace": ns}

    monkeypatch.setattr("core.api.core_facade.generate_fde_delivery_plan", _gen)
    req = dp_mod.DeliveryPlanGenerateRequest(
        customer_namespace=ns,
        requirement_text="x" * 25,
    )
    out = await dp_mod.generate_delivery_plan(req)
    assert out.data.get("plan_id") == "p1"
    evs = get_events(ns, run_id=ns, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.delivery_plan.generate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_sdk_generate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    ot = "ObjType1"
    store.create_run(ot, ot, total_stages=1)

    from apps.fde.api import sdk_routes as sdk_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.generate_knowledge_sdk",
        lambda *_a, **_k: {"status": "ok", "code": "pass"},
    )
    req = MagicMock()
    req.headers = {}
    out = await sdk_mod.sdk_generate_route(req, ot, x_aiplat_scopes="kb:read")
    assert out.get("status") == "ok"
    evs = get_events(ot, run_id=ot, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.sdk.generate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_source_policy_register_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "pol_1"
    store.create_run(pid, pid, total_stages=1)

    from apps.fde.api import source_policy_routes as sp_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.register_source_policy",
        lambda **_k: {"status": "ok", "policy_id": pid},
    )
    body = sp_mod.SourcePolicyBody(
        policy_id=pid,
        authority="a",
        freshness={"ttl_hours": 24},
        scope=["d1"],
        license="l",
        trust="t",
        conflict_rule="c",
        source_id="src1",
    )
    out = await sp_mod.register_source_policy_route(body=body, tenant_id="t1")
    assert out.get("policy_id") == pid or out.get("status") == "ok"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.source_policy.register"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_playbook_export_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "pb_exp_1"
    store.create_run(pid, pid, total_stages=1)

    from apps.misc.api import playbook as pb_mod
    from core.harness.execution.session_events import get_events

    class _M:
        def validate(self):
            return []

        def to_dict(self):
            return {"id": pid}

    monkeypatch.setattr(pb_mod, "PlaybookManifest", lambda **_k: _M())

    async def _pack(_m):
        return "/tmp/x.aipb"

    monkeypatch.setattr(pb_mod, "pack_playbook", _pack)
    out = await pb_mod.export_playbook(id=pid, name="n")
    assert out.get("status") == "exported"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "misc.playbook.export"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_learning_rollout_upsert_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    cid = "cand_roll_1"
    store.create_run(cid, cid, total_stages=1)

    from apps.learning.api import learning_misc as lm_mod
    from core.harness.execution.session_events import get_events

    class _Store:
        async def upsert_release_rollout(self, **_k):
            return {"candidate_id": cid}

    monkeypatch.setattr(lm_mod, "_store", lambda *_a, **_k: _Store())
    monkeypatch.setattr(
        lm_mod, "actor_from_http", lambda *_a, **_k: {"tenant_id": "t1"}
    )
    out = await lm_mod.upsert_release_rollout(
        {
            "session_id": cid,
            "target_type": "skill",
            "target_id": "s1",
            "candidate_id": cid,
        },
        MagicMock(),
    )
    assert out.get("status") == "ok"
    evs = get_events(cid, run_id=cid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "learning.rollouts.upsert"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_wiki_rebuild_product_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "wiki_prod_1"
    store.create_run(did, did, total_stages=1)

    from apps.fde.api import wiki_rebuild_routes as wr_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.project_facts_to_wiki_product",
        AsyncMock(return_value={"ok": True, "domain_id": did}),
    )
    body = wr_mod.WikiRebuildBody()
    out = await wr_mod.project_facts_to_wiki_product_route(
        body=body, tenant_id=did, domain_id=did
    )
    assert out.get("ok") is True
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.wiki_rebuild.product"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_runs_upsert_state_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    rid = "run_state_1"
    store.create_run(rid, rid, total_stages=1)

    from apps.eval.api import runs_eval as re_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(re_mod, "rbac_guard", AsyncMock(return_value=None))
    monkeypatch.setattr(re_mod, "actor_from_http", lambda *_a, **_k: {})
    monkeypatch.setattr(
        "core.api.core_facade.runs_eval_upsert_state",
        AsyncMock(return_value={"status": "ok", "run_id": rid}),
    )
    out = await re_mod.upsert_run_state(
        rid, {"session_id": rid, "state": "open"}, MagicMock()
    )
    assert out.get("run_id") == rid or out.get("status") == "ok"
    evs = get_events(rid, run_id=rid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "eval.runs.upsert_state"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_ontology_class_upsert_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "cls_up_1"
    store.create_run(did, did, total_stages=1)

    from apps.ontology_editor.api import domain_crud as dc_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(dc_mod, "resolve_request_tenant", lambda *_a, **_k: "t1")
    monkeypatch.setattr(
        "core.api.core_facade.upsert_ontology_class",
        lambda *_a, **_k: {"status": "ok", "class_name": "C1"},
    )
    out = await dc_mod.upsert_class(
        did, {"class_name": "C1", "class_data": {"x": 1}}, MagicMock()
    )
    assert out.get("status") == "ok"
    evs = get_events(did, run_id="C1", include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "ontology_editor.class.upsert"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_manuals_regenerate_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "man_regen_1"
    store.create_run(pid, pid, total_stages=1)

    from apps.fde.api import fde_manuals as fm_mod
    from core.harness.execution.session_events import get_events

    path = tmp_path / "manual.md"
    path.write_text("# m\n| 行业 | it |\n", encoding="utf-8")
    monkeypatch.setattr(fm_mod, "_get_manual_path", lambda *_a, **_k: str(path))
    monkeypatch.setattr(fm_mod, "_extract_custom_sections", lambda *_a, **_k: {})
    monkeypatch.setattr(
        fm_mod, "_generate_manual_content", lambda *_a, **_k: "# new\n"
    )
    monkeypatch.setattr(fm_mod, "os", SimpleNamespace(path=SimpleNamespace(exists=lambda p: True)))

    # bypass open via path already exists and write to same path
    import builtins

    real_open = builtins.open

    def _open(p, *a, **k):
        return real_open(p, *a, **k)

    monkeypatch.setattr("builtins.open", _open)

    out = await fm_mod.fde_regenerate_manual(pid)
    assert out.get("project_id") == pid
    evs = get_events(pid, run_id=out.get("version") or pid, include_non_progress=True)
    # also try with pid as run if version resolution differs
    if not any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.manuals.regenerate"
        for e in (evs or [])
    ):
        evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.manuals.regenerate"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_finetune_dataset_import_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    did = "ds_imp_1"
    store.create_run(did, did, total_stages=1)

    from apps.misc.api import finetune as ft_mod
    from core.harness.execution.session_events import get_events

    class _Mgr:
        def import_jsonl(self, *_a, **_k):
            return {"status": "ok", "dataset_id": did}

    monkeypatch.setattr(ft_mod, "_get_dataset_mgr", lambda: _Mgr())
    req = ft_mod.DatasetImportRequest(content='{"a":1}\n')
    out = await ft_mod.import_dataset(did, req)
    assert out.get("dataset_id") == did or out.get("status") == "ok"
    evs = get_events(did, run_id=did, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "finetune.datasets.import"
        for e in (evs or [])
    )
