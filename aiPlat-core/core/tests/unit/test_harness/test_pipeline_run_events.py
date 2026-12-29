"""P2-A1: pipeline run event log (append-only dual-write)."""
import os
import sys


def _fresh_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    from core.harness.execution.pipeline_run_store import get_pipeline_run_store
    return get_pipeline_run_store()


def test_append_and_list_events(tmp_path):
    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)

    store.append_run_event("r1", "pipeline_started", "", {"project": "demo"})
    store.append_run_event("r1", "stage_started", "s1", {"agent": "pm"})
    store.append_run_event("r1", "stage_completed", "s1", {"score": 0.9})

    evs = store.list_run_events("r1")
    assert len(evs) == 3
    assert evs[0]["event_type"] == "pipeline_started"
    assert evs[1]["stage_id"] == "s1"
    assert evs[2]["payload"]["score"] == 0.9
    # append order preserved (seq ascending)
    assert evs[0]["seq"] < evs[1]["seq"] < evs[2]["seq"]


def test_store_callback_dual_write(tmp_path):
    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)
    from core.api.routers.pipeline_execution import _make_store_callback

    cb = _make_store_callback("run-42", store)
    cb({"phase": "executing", "_current_stage_idx": 1, "pass_rate": 0.5})
    cb({"phase": "review", "_current_stage_idx": 2, "pass_rate": 0.7, "_hitl_stage_id": "s2"})
    cb({"phase": "done", "_current_stage_idx": 3, "pass_rate": 0.9})

    evs = store.list_run_events("run-42")
    types = [e["event_type"] for e in evs]
    assert types == ["pipeline_progress", "pipeline_hitl", "pipeline_finished"]


def test_replay_folds_events_into_state(tmp_path):
    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)

    store.append_run_event("r2", "pipeline_started", "", {"phase": "executing"})
    store.append_run_event("r2", "pipeline_progress", "1", {"phase": "executing", "current_stage_idx": 1, "pass_rate": 0.4})
    store.append_run_event("r2", "pipeline_progress", "2", {"phase": "executing", "current_stage_idx": 2, "pass_rate": 0.6})
    store.append_run_event("r2", "pipeline_finished", "3", {"phase": "done", "current_stage_idx": 3, "pass_rate": 0.9})

    d = store.replay_run_events("r2")
    assert d is not None
    assert d["phase"] == "done"
    assert d["current_stage_idx"] == 3
    assert d["pass_rate"] == 0.9
    assert d["event_count"] == 4
    assert d["derived"] is True
    assert d["last_terminal_event"] == "pipeline_finished"

    # no events → None
    assert store.replay_run_events("r-nope") is None


def test_full_state_event_cross_check(tmp_path):
    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)
    from core.api.routers.pipeline_execution import _make_store_callback

    store.create_run("run-x", "proj-x", total_stages=2)
    cb = _make_store_callback("run-x", store)
    cb({"phase": "executing", "_current_stage_idx": 1, "pass_rate": 0.5})
    cb({"phase": "done", "_current_stage_idx": 2, "pass_rate": 0.9})

    state = store.get_full_state_from_run_id("run-x")
    assert state.get("phase") == "done"
    assert state.get("event_derived", {}).get("phase") == "done"
    assert state.get("state_event_consistent") is True


def test_store_callback_persists_stage_tokens(tmp_path):
    """有 stages 配置时 tokens_used 以分阶段去重合计为准（防别名虚高）。"""
    sys.path.insert(0, ".")
    from core.harness.execution.pipeline_run_store import PipelineRunStore
    from core.api.routers.pipeline_execution import _make_store_callback

    db = tmp_path / "data" / "pipeline_runs.db"
    db.parent.mkdir(parents=True)
    store = PipelineRunStore(db_path=str(db))
    store.create_run("run-tok", "proj-tok", total_stages=2)
    # 为什么：无 skill 配置行时 callback 故意不把 bucket 全键相加（防镜像键虚高）
    store.upsert_stage(
        "run-tok",
        stage_id="s1",
        stage_idx=0,
        agent_id="a1",
        skill_name="skill_s1",
        artifact_key="s1",
        output_artifact="s1",
    )

    cb = _make_store_callback("run-tok", store)
    cb({
        "phase": "executing",
        "_current_stage_idx": 0,
        "tokens_used": 1200,
        "_stage_tokens_used": 300,
        "stage_tokens": {
            "s1": {"tokens": 1500, "prompt": 900, "completion": 600, "model": "deepseek-chat"},
        },
        "cost_used_usd": 0.012,
    })
    state = store.get_full_state("proj-tok")
    assert state.get("tokens_used") == 1500
    assert state.get("stage_tokens", {}).get("s1", {}).get("tokens") == 1500
    assert abs(float(state.get("cost_used_usd") or 0) - 0.012) < 1e-6


def test_store_callback_never_wipes_tokens_on_hitl_zero(tmp_path):
    """HITL 暂停若 state 丢了用量，不得把 DB tokens_used 刷成 0。"""
    sys.path.insert(0, ".")
    from core.harness.execution.pipeline_run_store import PipelineRunStore
    from core.api.routers.pipeline_execution import _make_store_callback

    db = tmp_path / "data" / "pipeline_runs.db"
    db.parent.mkdir(parents=True)
    store = PipelineRunStore(db_path=str(db))
    store.create_run("run-hitl-tok", "proj-hitl-tok", total_stages=2)
    store.upsert_stage(
        "run-hitl-tok",
        stage_id="qa_agent",
        stage_idx=1,
        agent_id="qa_agent",
        skill_name="test_case_generation",
        artifact_key="test_cases",
        output_artifact="test_cases",
    )
    cb = _make_store_callback("run-hitl-tok", store)
    cb({
        "phase": "executing",
        "_current_stage_idx": 1,
        "tokens_used": 800,
        "_stage_tokens_used": 200,
        "stage_tokens": {
            "test_cases": {"tokens": 1000, "model": "deepseek-chat"},
        },
    })
    # 模拟 HITL 回调时 live tokens 丢失
    cb({
        "phase": "paused",
        "_current_stage_idx": 1,
        "_hitl_stage_id": "qa_agent",
        "_hitl_output_artifact": "test_cases",
        "tokens_used": 0,
        "_stage_tokens_used": 0,
    })
    state = store.get_full_state("proj-hitl-tok")
    assert state.get("tokens_used") == 1000
    assert state.get("stage_tokens", {}).get("test_cases", {}).get("tokens") == 1000


def test_store_callback_inlines_hitl_artifact(tmp_path):
    """HITL 待审产物必须内联正文，不能只存可失效路径。"""
    sys.path.insert(0, ".")
    from core.harness.execution.pipeline_run_store import PipelineRunStore
    from core.api.routers.pipeline_execution import _make_store_callback

    db = tmp_path / "data" / "pipeline_runs.db"
    out = tmp_path / "out"
    out.mkdir()
    db.parent.mkdir(parents=True)
    store = PipelineRunStore(db_path=str(db))
    store.create_run("run-hitl-art", "proj-hitl-art", total_stages=1)
    body = '{"test_cases":[{"id":"TC1"}],"summary":"ok"}'
    cb = _make_store_callback("run-hitl-art", store)
    cb({
        "phase": "paused",
        "_current_stage_idx": 0,
        "_hitl_stage_id": "qa_agent",
        "_hitl_output_artifact": "test_cases",
        "output_dir": str(out),
        "test_cases": {"raw_output": body, "elapsed_sec": 1.2},
    })
    stages = store.get_stages("run-hitl-art")
    hit = next(s for s in stages if s.get("artifact_key") == "test_cases")
    assert body[:20] in str(hit.get("artifact_output") or "")
    assert not str(hit.get("artifact_output") or "").endswith("test_cases.json")
    state = store.get_full_state("proj-hitl-art")
    assert "TC1" in str((state.get("test_cases") or {}).get("raw_output") or "")


def test_atomic_update_refuses_stale_done_over_hitl_pause(tmp_path):
    """陈旧 done（更低 tokens、空 HITL）不得盖掉进行中的 HITL 暂停。"""
    sys.path.insert(0, ".")
    from core.harness.execution.pipeline_run_store import PipelineRunStore

    db = tmp_path / "data" / "pipeline_runs.db"
    db.parent.mkdir(parents=True)
    store = PipelineRunStore(db_path=str(db))
    store.create_run("run-stale", "proj-stale", total_stages=2)
    store.atomic_update_phase_and_hitl(
        "run-stale",
        phase="paused",
        current_stage_idx=1,
        hitl_stage_id="canvas_node_2",
        hitl_phase_name="review",
        hitl_output_artifact="architecture",
        tokens_used=90000,
    )
    store.atomic_update_phase_and_hitl(
        "run-stale",
        phase="done",
        current_stage_idx=0,
        hitl_stage_id="",
        hitl_phase_name="",
        hitl_output_artifact="",
        tokens_used=52181,
    )
    run = store.get_run("run-stale") or store.get_run_by_project("proj-stale")
    assert run["phase"] == "paused"
    assert run["_hitl_output_artifact"] == "architecture"
    assert int(run["tokens_used"] or 0) == 90000


def test_full_state_missing_file_stub(tmp_path):
    """路径失效且无正文时，get_full_state 须占位，避免阶段产出整行消失。"""
    sys.path.insert(0, ".")
    from core.harness.execution.pipeline_run_store import PipelineRunStore

    db = tmp_path / "data" / "pipeline_runs.db"
    db.parent.mkdir(parents=True)
    store = PipelineRunStore(db_path=str(db))
    store.create_run("run-miss", "proj-miss", total_stages=1)
    gone = str(tmp_path / "gone" / "test_cases.json")
    store.atomic_update_phase_and_hitl(
        "run-miss",
        phase="paused",
        current_stage_idx=0,
        hitl_stage_id="qa_agent",
        hitl_output_artifact="test_cases",
    )
    store.upsert_stage(
        "run-miss",
        "qa-agent",
        status="completed",
        artifact_key="test_cases",
        artifact_output=gone,
        elapsed_sec=1.0,
    )
    state = store.get_full_state("proj-miss")
    art = state.get("test_cases") or {}
    assert art.get("status") == "missing_file"
    assert "missing artifact file" in str(art.get("raw_output") or "")


def test_full_state_drift_flags_and_warns(tmp_path, caplog):
    """P3-1: dual-track drift must be visible — inconsistent snapshot/event
    phases set state_event_consistent=False and raise a WARNING (read path
    stays side-effect free, never blocks)."""
    import logging

    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)

    # event log says done, snapshot row still in initial phase → drift
    store.create_run("run_drift", "proj_drift", total_stages=1)
    store.append_run_event("run_drift", "pipeline_finished", "",
                           {"phase": "done", "current_stage_idx": 1, "pass_rate": 0.9})

    with caplog.at_level(logging.WARNING, logger="core.harness.execution.pipeline_run_store"):
        state = store.get_full_state_from_run_id("run_drift")

    assert state.get("phase") != "done"           # snapshot not updated
    assert state.get("event_derived", {}).get("phase") == "done"
    assert state.get("state_event_consistent") is False
    assert any("drift" in r.message and "run_drift" in r.message for r in caplog.records)


def test_full_state_no_events_no_drift_flag(tmp_path):
    """No events on disk → cross-check skipped (flag absent, no warning)."""
    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)

    store.create_run("run_plain", "proj_plain", total_stages=1)
    state = store.get_full_state_from_run_id("run_plain")
    assert "state_event_consistent" not in state
    assert "event_derived" not in state


# ── 事件源纯度 (fork 会话能力): fork 血缘 + 派生状态继承 ──────────


def test_fork_run_from_events_inherits_state_and_lineage(tmp_path):
    """Fork folds the source event log into a new run that inherits stage
    progress / pass_rate, records a pipeline_forked event, and keeps the
    source event log untouched (append-only purity)."""
    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)

    store.append_run_event("src_1", "pipeline_started", "", {"phase": "executing"})
    store.append_run_event("src_1", "pipeline_progress", "1",
                           {"phase": "executing", "current_stage_idx": 1, "pass_rate": 0.4})
    store.append_run_event("src_1", "pipeline_progress", "2",
                           {"phase": "executing", "current_stage_idx": 2, "pass_rate": 0.6})

    folded = store.fork_run_from_events("src_1", "fork_1", "proj_fork",
                                        note="continue from stage 2")
    assert folded is not None
    assert folded["current_stage_idx"] == 2
    assert folded["pass_rate"] == 0.6
    assert folded["event_count"] == 3

    # 新 run 行继承派生状态，phase 归位 executing（从分叉点继续）
    state = store.get_full_state_from_run_id("fork_1")
    assert state.get("_current_stage_idx") == 2
    assert state.get("phase") == "executing"
    assert abs(state.get("pass_rate", 0.0) - 0.6) < 1e-9

    # fork 血缘事件写入新 run 的事件日志（append-only），携带继承的分叉点状态
    evs = store.list_run_events("fork_1")
    assert evs[0]["event_type"] == "pipeline_forked"
    assert evs[0]["payload"]["parent_run_id"] == "src_1"
    assert evs[0]["payload"]["source_event_count"] == 3
    assert evs[0]["payload"]["note"] == "continue from stage 2"
    assert evs[0]["payload"]["current_stage_idx"] == 2
    assert abs(evs[0]["payload"]["pass_rate"] - 0.6) < 1e-9

    # 事件源纯度：子 run 状态可纯从自身事件日志重建（fork 点被 pipeline_forked 折叠）
    derived = store.replay_run_events("fork_1")
    assert derived is not None
    assert derived["current_stage_idx"] == 2
    assert abs(derived["pass_rate"] - 0.6) < 1e-9
    assert derived["event_count"] == 1  # 仅 fork 事件即足以重建分叉点
    assert state.get("event_derived", {}).get("current_stage_idx") == 2

    # 源 run 事件日志未被污染（事件源纯度：fork 不写回父）
    assert [e["event_type"] for e in store.list_run_events("src_1")] == [
        "pipeline_started", "pipeline_progress", "pipeline_progress"
    ]

    # 血缘查询：src_1 → fork_1
    assert store.list_forked_runs("src_1") == ["fork_1"]


def test_fork_from_run_without_events_returns_none(tmp_path):
    """A run with no event log has nothing to fold → fork returns None."""
    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)

    store.create_run("src_empty", "proj_empty", total_stages=3)
    assert store.fork_run_from_events("src_empty", "fork_empty") is None
    assert store.list_forked_runs("src_empty") == []


def test_list_forked_runs_multiple_children(tmp_path):
    """Fork lineage query returns all children in reverse order (newest first)."""
    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)

    store.append_run_event("parent_1", "pipeline_started", "", {"phase": "executing"})
    store.append_run_event("parent_1", "pipeline_progress", "1",
                           {"phase": "executing", "current_stage_idx": 1, "pass_rate": 0.5})
    store.fork_run_from_events("parent_1", "child_a", "proj_x")
    store.fork_run_from_events("parent_1", "child_b", "proj_x")
    store.append_run_event("other_1", "pipeline_started", "", {"phase": "executing"})
    store.fork_run_from_events("other_1", "child_c", "proj_y")

    children = store.list_forked_runs("parent_1")
    assert sorted(children) == ["child_a", "child_b"]
    assert children == ["child_b", "child_a"]  # seq DESC → newest first
    assert store.list_forked_runs("other_1") == ["child_c"]
    assert store.list_forked_runs("parent_1", limit=1) == ["child_b"]


def test_parse_hitl_action_encodes_reject_feedback():
    """跨 worker 驳回须把 feedback 编进 _hitl_action。"""
    from core.harness.execution.pipeline_run_store import PipelineRunStore

    assert PipelineRunStore.parse_hitl_action("approve") == ("approve", "")
    assert PipelineRunStore.parse_hitl_action("reject") == ("reject", "")
    assert PipelineRunStore.parse_hitl_action("reject\x1fcover FR-001") == (
        "reject",
        "cover FR-001",
    )
    assert PipelineRunStore.parse_hitl_action("") == ("", "")


def test_write_hitl_action_persists_reject_feedback(tmp_path):
    sys.path.insert(0, ".")
    store = _fresh_store(tmp_path)
    store.create_run("run_hitl_fb", "proj_hitl_fb", total_stages=1)
    store.update_run_phase("run_hitl_fb", "paused")
    assert store.write_hitl_action("proj_hitl_fb", "reject", feedback="gap: FR-001")
    raw = store.poll_hitl_action("run_hitl_fb")
    action, fb = store.parse_hitl_action(raw)
    assert action == "reject"
    assert "FR-001" in fb
