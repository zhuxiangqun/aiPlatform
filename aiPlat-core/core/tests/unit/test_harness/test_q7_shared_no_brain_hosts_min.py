"""Q7-shared-no-brain-hosts-min：shared_session 不得附着 brain_hosts / 不得 assert。"""

from __future__ import annotations

import os
from types import SimpleNamespace
from unittest.mock import patch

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
        return SimpleNamespace(success=True, output="shared ok", tokens_used=1)

    def add_tool(self, *_a, **_k):
        return None


@pytest.mark.asyncio
async def test_shared_session_result_has_empty_brain_hosts(tmp_path, monkeypatch):
    _reset_store(tmp_path)
    monkeypatch.setenv("AIPLAT_HOST_ID", "should-not-list")
    from core.apps.agents.subagent.coordinator import SubagentCoordinator
    from core.harness.kernel.execution_context import (
        ActiveRequestContext,
        reset_active_request_context,
        set_active_request_context,
    )

    parent = "sess_q7_shared_no_hosts"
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

    with patch(
        "core.harness.execution.session_events.assert_q7_gold_path",
        side_effect=AssertionError("assert_q7 must not run on shared_session"),
    ):
        try:
            res = await coord.execute_single("do work", "worker_s", shared_session=True)
            assert res.success is True
            assert list(res.brain_hosts or []) == []
        finally:
            reset_active_request_context(token)
