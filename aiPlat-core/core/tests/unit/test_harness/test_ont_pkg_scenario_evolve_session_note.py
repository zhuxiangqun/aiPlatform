"""default-path：ontology package / scenario merge / evolve approve·reject·rb / graph import / garden / memory import / kmig drill / slice ingest / prompt rollback Session note。"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_ontology_package_publish_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "ont_pkg_1"
    store.create_run(pid, pid, total_stages=1)

    from apps.fde.api import ontology_package_routes as op_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.publish_ontology_package",
        lambda **_k: {"status": "ok", "package_id": pid},
    )
    body = op_mod.PackagePublishBody(
        package_id=pid, version="1.0.0", schema=["A"], actions=[], functions=[]
    )
    out = await op_mod.publish_ontology_package_route(body=body, tenant_id="t1")
    assert out.get("status") == "ok"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.ontology_package.publish"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_scenario_approve_merge_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "scen_merge_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import scenario_routes as sc_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.approve_knowledge_scenario_merge",
        lambda **_k: {"status": "approved"},
    )
    body = sc_mod.ScenarioApproveBody(approver="a1")
    out = await sc_mod.approve_merge_route(sid, body=body, tenant_id="t1")
    assert out.get("status") == "approved"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.scenarios.approve_merge"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_evolve_approve_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "evolve_appr_1"
    store.create_run(pid, pid, total_stages=1)

    from apps.fde.api import fde_phase4 as p4_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.approve_fde_evolve_proposal",
        lambda *_a, **_k: {"id": pid},
    )
    req = p4_mod.EvolveReviewRequest(actor="a1")
    out = await p4_mod.approve_evolve(pid, req)
    assert out.get("message") == "approved"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.evolve.approve"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_evolve_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    pid = "evolve_rb_1"
    store.create_run(pid, pid, total_stages=1)

    from apps.fde.api import fde_phase4 as p4_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.rollback_fde_evolve_proposal",
        lambda *_a, **_k: {"id": pid},
    )
    req = p4_mod.EvolveReviewRequest(actor="a1")
    out = await p4_mod.rollback_evolve(pid, req)
    assert out.get("message") == "rolled_back"
    evs = get_events(pid, run_id=pid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.evolve.rollback"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_graph_import_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "graph_imp_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import action_routes as ar_mod
    from core.harness.execution.session_events import get_events

    # Force table_map path with heavy deps mocked away
    class _G:
        def save(self):
            return None

    monkeypatch.setattr(
        "core.api.core_facade.GraphIndex",
        SimpleNamespace(
            _loaded_instances={},
            load=lambda *_a, **_k: _G(),
        ),
    )
    monkeypatch.setattr(
        "core.apps.fde.service.abox_connector.ensure_connector_config",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.apps.fde.service.abox_connector.import_table_map_payload",
        lambda *_a, **_k: {"rows": 1},
    )
    monkeypatch.setattr(ar_mod, "fde_graph_tenant", lambda: "t1")

    out = await ar_mod.import_graph_payload(
        {
            "domain_id": sid,
            "source_type": "table_map",
            "session_id": sid,
            "rows": [{"id": "1"}],
        }
    )
    assert out.get("status") == "imported"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.graph.import"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_knowledge_garden_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "garden_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde as fde_mod
    from core.harness.execution.session_events import get_events

    class _Res:
        def to_dict(self):
            return {"ok": True}

    class _Garden:
        def run(self, **_k):
            return _Res()

    monkeypatch.setattr("core.api.core_facade.AutoGarden", lambda: _Garden())

    out = await fde_mod.run_auto_garden({"session_id": sid, "collection_id": sid})
    assert out.get("ok") is True
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source") == "fde.knowledge.garden"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_memory_import_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "mem_imp_1"
    store.create_run(sid, sid, total_stages=1)

    from api.routers import memory_import as mi_mod
    from core.harness.execution.session_events import get_events

    async def _imp(**_k):
        return {"imported": 1, "session_id": sid}

    monkeypatch.setattr("core.api.core_facade.import_claude_memories", _imp)

    out = await mi_mod.import_claude_memories(
        {"session_id": sid, "max_sessions": 2}, _auth="t"
    )
    assert out.get("status") == "ok"
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "platform.memory.import"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_kmig_rollback_drill_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    jid = "kmig_drill_1"
    store.create_run(jid, jid, total_stages=1)

    from apps.fde.api import knowledge_migration_routes as km_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.rollback_drill_knowledge_migration",
        lambda *_a, **_k: {"status": "ok", "job_id": jid},
    )
    body = km_mod.RollbackDrillBody()
    out = await km_mod.rollback_drill_knowledge_migration_route(
        jid, body=body, tenant_id="t1"
    )
    assert out.get("status") == "ok"
    evs = get_events(jid, run_id=jid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.knowledge_migration.rollback_drill"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_slice_evidence_ingest_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    sid = "slice_ing_1"
    store.create_run(sid, sid, total_stages=1)

    from apps.fde.api import fde_slice as sl_mod
    from core.harness.execution.session_events import get_events

    monkeypatch.setattr(
        "core.api.core_facade.ingest_slice_evidence",
        lambda **_k: {"ok": True, "ingest_id": "i1"},
    )
    body = sl_mod.SliceEvidenceIngestRequest(scenario_id=sid, run_id=sid, events=[])
    out = await sl_mod.slice_evidence_ingest(body)
    assert out.data.get("ok") is True
    evs = get_events(sid, run_id=sid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "fde.slice.evidence_ingest"
        for e in (evs or [])
    )


@pytest.mark.asyncio
async def test_prompt_template_release_rollback_notes_session(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    store = prs.get_pipeline_run_store()
    tid = "prompt_rb_1"
    store.create_run(tid, tid, total_stages=1)

    from apps.prompt.api import prompt_templates as pt_mod
    from core.harness.execution.session_events import get_events

    class _Store:
        async def get_prompt_template(self, template_id):
            return {
                "template_id": template_id,
                "metadata": {
                    "release": {
                        "version": "2",
                        "previous_release": {"version": "1"},
                    }
                },
            }

        async def update_prompt_template_metadata(self, **_k):
            return None

    monkeypatch.setattr(pt_mod, "_store", lambda: _Store())
    monkeypatch.setattr(pt_mod, "_parse_prompt_metadata", lambda tpl: tpl.get("metadata") or {})
    monkeypatch.setattr(pt_mod, "_new_change_id", lambda: tid)
    monkeypatch.setattr(pt_mod, "actor_from_http", lambda *_a, **_k: {"actor_id": "a1"})
    monkeypatch.setattr(pt_mod, "_record_changeset", AsyncMock())
    monkeypatch.setattr(pt_mod, "governance_links", lambda **_k: {})

    out = await pt_mod.rollback_prompt_template_release(
        tid, {"require_approval": False}, MagicMock()
    )
    assert out.get("status") == "rolled_back"
    evs = get_events(tid, run_id=tid, include_non_progress=True)
    assert any(
        (getattr(e, "payload", None) or {}).get("source")
        == "prompt.templates.release_rollback"
        for e in (evs or [])
    )
