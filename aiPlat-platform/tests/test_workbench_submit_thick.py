"""workbench POST /submit 厚路径：稳定 session_id + core_chat，模拟为 fallback。"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def test_resolve_workbench_session_id_explicit():
    from apps.workbench.api.workbench import _resolve_workbench_session_id

    assert (
        _resolve_workbench_session_id(
            "wb-deadbeef",
            capability="qa",
            body={"session_id": "wb_custom_sess"},
        )
        == "wb_custom_sess"
    )


def test_resolve_workbench_session_id_tenant_user():
    from apps.workbench.api.workbench import _resolve_workbench_session_id

    sid = _resolve_workbench_session_id(
        "wb-deadbeef",
        capability="code_review",
        body={"tenant_id": "t1", "user_id": "u2"},
    )
    assert sid == "wb_code_review_t1_u2"


def test_resolve_workbench_session_id_falls_back_to_run_id():
    from apps.workbench.api.workbench import _resolve_workbench_session_id

    assert (
        _resolve_workbench_session_id("wb-abcdef01", capability="general", body={})
        == "wb-abcdef01"
    )


def test_resolve_workbench_agent_map():
    from apps.workbench.api.workbench import _resolve_workbench_agent

    assert _resolve_workbench_agent("qa") == "qa_agent"
    assert _resolve_workbench_agent("code_review") == "autoreview_reviewer"
    assert _resolve_workbench_agent("unknown_x") == "employee_agent"


@pytest.mark.asyncio
async def test_run_workbench_task_uses_core_chat(monkeypatch):
    from apps.workbench.api import workbench as wb

    monkeypatch.delenv("AIPLAT_WORKBENCH_SIMULATE", raising=False)
    run_id = "wb-thick01"
    wb._tasks[run_id] = {
        "run_id": run_id,
        "capability": "qa",
        "description": "hello",
        "status": "running",
        "progress": {
            "current_step": 0,
            "total_steps": 4,
            "steps": [
                {"name": "分析请求", "status": "running"},
                {"name": "执行任务", "status": "pending"},
                {"name": "生成结果", "status": "pending"},
                {"name": "质量检查", "status": "pending"},
            ],
        },
        "result": None,
    }

    fake_result = MagicMock()
    fake_result.reply = "OK from agent"
    fake_result.trace_id = "chat_abc"
    fake_result.skills_used = []

    with patch(
        "core.api.core_facade.best_model_for_purpose", return_value="mock-chat"
    ), patch(
        "core.api.core_facade.create_selected_adapter", return_value=object()
    ), patch(
        "core.api.intents.core_chat", new_callable=AsyncMock, return_value=fake_result
    ) as mock_chat:
        await wb._run_workbench_task(
            run_id,
            task="hello",
            capability="qa",
            spec_id="",
            session_id="wb_qa_t_u",
            agent_name="qa_agent",
        )

    assert mock_chat.await_count == 1
    ctx = mock_chat.await_args.args[0]
    assert ctx.agent_name == "qa_agent"
    assert ctx.session_id == "wb_qa_t_u"
    entry = wb._tasks[run_id]
    assert entry["status"] == "completed"
    assert entry["mode"] == "agent"
    assert entry["result"]["summary"] == "OK from agent"
    assert entry["result"]["session_id"] == "wb_qa_t_u"


@pytest.mark.asyncio
async def test_run_workbench_task_simulate_flag(monkeypatch):
    from apps.workbench.api import workbench as wb

    monkeypatch.setenv("AIPLAT_WORKBENCH_SIMULATE", "1")
    run_id = "wb-sim01"
    wb._tasks[run_id] = {
        "run_id": run_id,
        "capability": "general",
        "description": "sim task",
        "status": "running",
        "session_id": run_id,
        "agent_name": "employee_agent",
        "progress": {
            "current_step": 0,
            "total_steps": 4,
            "steps": [
                {"name": "分析请求", "status": "running"},
                {"name": "执行任务", "status": "pending"},
                {"name": "生成结果", "status": "pending"},
                {"name": "质量检查", "status": "pending"},
            ],
        },
        "result": None,
    }

    with patch.object(
        wb, "_simulate_task_completion", new_callable=AsyncMock
    ) as mock_sim, patch(
        "core.api.intents.core_chat", new_callable=AsyncMock
    ) as mock_chat:
        # speed up: simulate is mocked
        await wb._run_workbench_task(
            run_id,
            task="sim task",
            capability="general",
            spec_id="",
            session_id=run_id,
            agent_name="employee_agent",
        )

    mock_sim.assert_awaited_once()
    mock_chat.assert_not_called()


@pytest.mark.asyncio
async def test_run_workbench_task_no_model_falls_back(monkeypatch):
    from apps.workbench.api import workbench as wb

    monkeypatch.delenv("AIPLAT_WORKBENCH_SIMULATE", raising=False)
    run_id = "wb-nomodel"
    wb._tasks[run_id] = {
        "run_id": run_id,
        "capability": "general",
        "description": "x",
        "status": "running",
        "progress": {
            "current_step": 0,
            "total_steps": 4,
            "steps": [
                {"name": "a", "status": "running"},
                {"name": "b", "status": "pending"},
                {"name": "c", "status": "pending"},
                {"name": "d", "status": "pending"},
            ],
        },
        "result": None,
    }

    with patch(
        "core.api.core_facade.best_model_for_purpose", return_value=""
    ), patch.object(
        wb, "_simulate_task_completion", new_callable=AsyncMock
    ) as mock_sim:
        await wb._run_workbench_task(
            run_id,
            task="x",
            capability="general",
            spec_id="",
            session_id=run_id,
            agent_name="employee_agent",
        )

    mock_sim.assert_awaited_once()
