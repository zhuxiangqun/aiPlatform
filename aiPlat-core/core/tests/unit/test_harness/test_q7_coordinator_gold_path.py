"""Q7-coordinator-fixture-min：SubagentCoordinator 默认独立子 session 满足金路径。"""

from __future__ import annotations

import os
from types import SimpleNamespace

import pytest


def _reset_store(tmp_path):
    os.environ["AIPLAT_HOME"] = str(tmp_path)
    import core.harness.execution.pipeline_run_store as prs

    prs._store = None
    return prs.get_pipeline_run_store()


class _Cfg:
    system_prompt = ""
    timeout = 5
    max_context_tokens = 128
    allowed_tools: list = []

    def can_use_tool(self, *_a, **_k):
        return False


class _Inst:
    def __init__(self):
        self.config = _Cfg()
        self.state = "pending"
        self.started_at = None
        self.completed_at = None
        self.agent_ref = None


class _Agent:
    async def execute(self, *_a, **_k):
        return SimpleNamespace(success=True, output="coord child ok", tokens_used=1)

    def add_tool(self, *_a, **_k):
        return None


@pytest.mark.asyncio
async def test_coordinator_independent_satisfies_q7(tmp_path, monkeypatch):
    _reset_store(tmp_path)
    from core.apps.agents.subagent.coordinator import SubagentCoordinator
    from core.harness.execution.session_events import q7_gold_path_satisfied
    from core.harness.kernel.execution_context import (
        ActiveRequestContext,
        reset_active_request_context,
        set_active_request_context,
    )

    parent = "sess_q7_coord_parent"
    token = set_active_request_context(
        ActiveRequestContext(user_id="t", session_id=parent, entrypoint="test")
    )

    async def _create_instance(*, name, session_id):
        return _Inst()

    coord = SubagentCoordinator(
        create_agent_fn=lambda **_k: _Agent(),
        get_tool_registry_fn=lambda: SimpleNamespace(get=lambda *_a, **_k: None),
    )
    monkeypatch.setattr(coord, "create_instance", _create_instance)

    async def _summ(text, max_chars=500):
        return str(text)[:max_chars]

    monkeypatch.setattr(coord, "_summarize_output", _summ)
    try:
        from core.api.core_facade import assert_q7_gold_path

        res = await coord.execute_single("do work", "worker_a", shared_session=False)
        assert res.success is True
        assert q7_gold_path_satisfied(parent) is True
        # 生产硬门：coordinator 独立子路径后 assert 可再验
        view = assert_q7_gold_path(parent)
        assert view.get("q7_gold_path_satisfied") is True
    finally:
        reset_active_request_context(token)


@pytest.mark.asyncio
async def test_coordinator_shared_does_not_satisfy_q7(tmp_path, monkeypatch):
    _reset_store(tmp_path)
    from core.apps.agents.subagent.coordinator import SubagentCoordinator
    from core.harness.execution.session_events import q7_gold_path_satisfied
    from core.harness.kernel.execution_context import (
        ActiveRequestContext,
        reset_active_request_context,
        set_active_request_context,
    )

    parent = "sess_q7_coord_shared"
    token = set_active_request_context(
        ActiveRequestContext(user_id="t", session_id=parent, entrypoint="test")
    )

    async def _create_instance(*, name, session_id):
        return _Inst()

    coord = SubagentCoordinator(
        create_agent_fn=lambda **_k: _Agent(),
        get_tool_registry_fn=lambda: SimpleNamespace(get=lambda *_a, **_k: None),
    )
    monkeypatch.setattr(coord, "create_instance", _create_instance)

    async def _summ(text, max_chars=500):
        return str(text)[:max_chars]

    monkeypatch.setattr(coord, "_summarize_output", _summ)
    try:
        res = await coord.execute_single("do work", "worker_b", shared_session=True)
        assert res.success is True
        assert q7_gold_path_satisfied(parent) is False
    finally:
        reset_active_request_context(token)
