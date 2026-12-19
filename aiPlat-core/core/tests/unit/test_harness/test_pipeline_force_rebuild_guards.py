"""强制重建守卫：旧 HITL persist 不得顶回；paused 须被 replace 取消。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_persist_callback_skips_cancelled_and_non_owner(tmp_path, monkeypatch):
    """cancelled / __pending__ / 非 owner run 的晚到 persist 必须 no-op。"""
    from core.harness.execution import pipeline_run_store as prs
    import core.api.routers.pipeline_execution as pe

    db = tmp_path / "pipeline_runs.db"
    store = prs.PipelineRunStore(str(db))
    monkeypatch.setattr(prs, "get_pipeline_run_store", lambda: store)

    rid_old = "run_old"
    rid_new = "run_new"
    pid = "prj_force_rebuild"
    store.create_run(run_id=rid_old, project_id=pid, total_stages=2, tokens_budget=1000)
    store.update_run_phase(rid_old, "paused")

    pe._building_flags[pid] = "__pending__"
    cb_old = pe._make_store_callback(rid_old, store)
    cb_old({"phase": "executing", "project_id": pid, "_current_stage_idx": 1, "tokens_used": 99})
    row = store.get_run_by_id(rid_old)
    assert row is not None
    # __pending__ 期间旧 run 不得被 bump 成 executing
    assert str(row.get("phase")) == "paused"

    store.update_run_phase(rid_old, "cancelled")
    pe._building_flags[pid] = rid_new
    cb_old({"phase": "executing", "project_id": pid, "_current_stage_idx": 0, "tokens_used": 1})
    row2 = store.get_run_by_id(rid_old)
    assert str(row2.get("phase")) == "cancelled"

    pe._building_flags.pop(pid, None)


def test_replace_active_phases_include_paused():
    """replace=true 时 active 相位须覆盖 HITL paused（源码契约）。"""
    import inspect
    import core.api.routers.pipeline_execution as pe

    src = inspect.getsource(pe.pipeline_run)
    assert "paused" in src
    assert "awaiting_approval" in src
    assert 'replace' in src
    assert "__pending__" in src
