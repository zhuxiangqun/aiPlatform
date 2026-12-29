"""生成契约同阶段打回：GENERATION_CONTRACT（非 L0/L1）。"""

from __future__ import annotations

from core.harness.execution.phase import PipelinePhase
from core.harness.execution.pipeline_skill_runner import format_generation_contract_feedback


def test_format_generation_contract_feedback_prefix_and_items():
    text = format_generation_contract_feedback(
        ["bom_product_mismatch:task_status_aggregation", "bom_product_mismatch:other"],
        attempt=1,
        max_attempts=2,
    )
    assert text.startswith("GENERATION_CONTRACT:")
    assert "attempt 1/2" in text
    assert "task_status_aggregation" in text
    assert "FILE" in text


def test_format_generation_contract_feedback_empty_blocking():
    text = format_generation_contract_feedback([], attempt=2, max_attempts=2)
    assert text.startswith("GENERATION_CONTRACT:")
    assert "attempt 2/2" in text


def test_contract_blocking_schedules_same_stage_retry_state():
    """模拟 skill_runner 契约打回分支写入的状态（非 UI 碰运气重做）。"""
    stage_id = "ae"
    skill_name = "agent_engineering"
    artifact_key = "agent_app"
    blocking = ["bom_product_mismatch:task_status_aggregation"]
    gate = {"contract_generation_retries": 2, "fail_on_agent_app_contract": True}
    state = {
        f"_contract_gen_retry_{stage_id}": 0,
        artifact_key: {"raw_output": "x"},
    }
    retry_key = f"_contract_gen_retry_{stage_id}"
    used = int(state.get(retry_key) or 0)
    max_retry = int(gate.get("contract_generation_retries") or 0)
    assert max_retry > 0 and used < max_retry
    next_n = used + 1
    state[retry_key] = next_n
    state["_reject_feedback"] = format_generation_contract_feedback(
        blocking, attempt=next_n, max_attempts=max_retry
    )
    state.pop(artifact_key, None)
    state["error"] = ""
    state["phase"] = PipelinePhase.EXECUTING
    state["_constraint_retry_pending"] = True
    state["_last_action_reason"] = "contract_generation_retry"
    state["_generation_contract_defect"] = {
        "blocking": blocking,
        "attempt": next_n,
        "max_attempts": max_retry,
        "message": "agent_app contract blocking: " + "; ".join(blocking),
    }

    assert state["_constraint_retry_pending"] is True
    assert state["_reject_feedback"].startswith("GENERATION_CONTRACT:")
    assert artifact_key not in state
    assert state[retry_key] == 1
    assert state["_last_action_reason"] == "contract_generation_retry"
    assert skill_name  # silence unused in assert path


def test_contract_retries_exhausted_means_fail_closed():
    retry_key = "_contract_gen_retry_ae"
    state = {retry_key: 2}
    max_retry = 2
    used = int(state.get(retry_key) or 0)
    assert not (max_retry > 0 and used < max_retry)


def test_missing_file_blob_is_contract_blocking():
    """uses_file_output 无 ## FILE: 时必须进入契约阻断，不能只靠 min_length。"""
    stage_uses_file = True
    result = "### 步骤1：这是查询改写任务，不是代码生成任务"
    blocking = []
    if stage_uses_file and "## FILE:" not in result:
        blocking.append("missing_file_blob")
    assert blocking == ["missing_file_blob"]
    text = format_generation_contract_feedback(blocking, attempt=1, max_attempts=2)
    assert text.startswith("GENERATION_CONTRACT:")
    assert "missing_file_blob" in text


def test_generation_contract_feedback_cleared_after_success():
    state = {
        "_reject_feedback": "GENERATION_CONTRACT: attempt 1/2. fixed now",
    }
    rf = str(state.get("_reject_feedback") or "")
    if rf.lstrip().startswith("GENERATION_CONTRACT:"):
        state.pop("_reject_feedback", None)
    assert "_reject_feedback" not in state
    # HITL L0/L1 反馈保留
    state["_reject_feedback"] = "MUST fix on regenerate — cover each gap"
    rf2 = str(state.get("_reject_feedback") or "")
    if rf2.lstrip().startswith("GENERATION_CONTRACT:"):
        state.pop("_reject_feedback", None)
    assert state.get("_reject_feedback", "").startswith("MUST fix")
