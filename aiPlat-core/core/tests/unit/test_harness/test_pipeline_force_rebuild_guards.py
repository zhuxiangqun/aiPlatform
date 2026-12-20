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


def test_get_run_by_project_prefers_non_terminal(tmp_path, monkeypatch):
    """强制重建空窗：旧 cancelled 的 updated_at 更新时，仍应返回新非终态 run。"""
    from core.harness.execution import pipeline_run_store as prs

    db = tmp_path / "pipeline_runs.db"
    store = prs.PipelineRunStore(str(db))
    monkeypatch.setattr(prs, "get_pipeline_run_store", lambda: store)

    pid = "prj_cancel_gap"
    store.create_run(run_id="run_old", project_id=pid, total_stages=2, tokens_budget=1000)
    store.create_run(run_id="run_new", project_id=pid, total_stages=2, tokens_budget=1000)
    store.update_run_phase("run_new", "executing")
    # 后写 cancelled，updated_at 更新 → 旧 ORDER BY updated_at 会误选 old
    store.update_run_phase("run_old", "cancelled")

    cur = store.get_run_by_project(pid)
    assert cur is not None
    assert cur["run_id"] == "run_new"
    assert cur["phase"] == "executing"


def test_get_full_state_missing_artifact_path_is_stub_not_path_leak(tmp_path, monkeypatch):
    """rebuild 删掉 json 后：占位 missing_file，禁止把绝对路径串当正文。"""
    from core.harness.execution import pipeline_run_store as prs

    db = tmp_path / "pipeline_runs.db"
    store = prs.PipelineRunStore(str(db))
    monkeypatch.setattr(prs, "get_pipeline_run_store", lambda: store)

    pid = "prj_path_leak"
    out = tmp_path / "output" / pid
    out.mkdir(parents=True)
    rid = "run_path_leak"
    store.create_run(run_id=rid, project_id=pid, total_stages=2, tokens_budget=1000)
    store._execute(
        "UPDATE pipeline_runs SET output_dir = ? WHERE run_id = ?",
        (str(out), rid),
    )
    ghost = str(out / "architecture.json")  # 文件不存在
    store.upsert_stage(
        run_id=rid,
        stage_id="architect",
        stage_idx=1,
        status="completed",
        artifact_key="architecture",
        artifact_output=ghost,
        elapsed_sec=0.0,
    )
    (out / "prd.json").write_text('{"title":"ok"}', encoding="utf-8")
    store.upsert_stage(
        run_id=rid,
        stage_id="pm",
        stage_idx=0,
        status="completed",
        artifact_key="prd",
        artifact_output=str(out / "prd.json"),
        elapsed_sec=1.0,
    )

    st = store.get_full_state(pid)
    art = st.get("architecture") or {}
    assert art.get("status") == "missing_file"
    raw = str(art.get("raw_output") or "")
    assert "missing artifact file" in raw
    # 不得把裸路径当正文（前端曾把路径长度当「58 字符」产出）
    assert raw.strip() != ghost
    assert not raw.strip().endswith("architecture.json")
    assert st.get("prd", {}).get("raw_output") == '{"title":"ok"}'
