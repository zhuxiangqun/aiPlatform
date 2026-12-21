from __future__ import annotations

import os
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Optional
from unittest.mock import AsyncMock

import pytest

from core.harness.execution.tool_calling import parse_tool_call, parse_action_call
from core.harness.execution.loop import ReActLoop
from core.harness.interfaces.loop import LoopState, LoopConfig, LoopStateEnum


def test_parse_tool_call_structured_json():
    text = """```json
{"tool":"search","args":{"q":"x"}}
```"""
    parsed = parse_tool_call(text)
    assert parsed is not None
    assert parsed.tool_name == "search"
    assert parsed.tool_args == {"q": "x"}
    assert parsed.format == "json"


def test_parse_tool_call_openai_style():
    text = '{"name":"search","arguments":"{\\"q\\":\\"x\\"}"}'
    parsed = parse_tool_call(text)
    assert parsed is not None
    assert parsed.tool_name == "search"
    assert parsed.tool_args == {"q": "x"}


def test_parse_tool_call_action_fallback():
    text = 'ACTION: search: {\"q\":\"x\"}'
    parsed = parse_tool_call(text)
    assert parsed is not None
    assert parsed.tool_name == "search"
    assert parsed.tool_args == {"q": "x"}
    assert parsed.format == "action"


def test_parse_tool_call_rejects_action_substring_tokens():
    # Old bug: "ACTION:" in "INACTION:" / "RETRACTION:" / "FRACTION:" → fake tool.
    assert parse_tool_call("INACTION: leave things alone") is None
    assert parse_tool_call("RETRACTION: previous claim was wrong") is None
    assert parse_tool_call("FRACTION: 1/2") is None
    assert parse_tool_call("No ACTION: do not call tools") is None
    assert parse_tool_call("The recommendation is INACTION: stay put") is None
    # Line-leading ACTION still works after prose.
    multi = "Thought: maybe later.\nACTION: search: {\"q\":\"x\"}"
    parsed = parse_tool_call(multi)
    assert parsed is not None
    assert parsed.tool_name == "search"
    assert parsed.tool_args == {"q": "x"}


def test_parse_action_call_rejects_skill_substring_tokens():
    assert parse_action_call("UPSKILL: training plan") is None
    assert parse_action_call("DESKILL: remove this") is None
    skill = parse_action_call("SKILL: summarize: {\"text\":\"x\"}")
    assert skill is not None
    assert skill.kind == "skill"
    assert skill.name == "summarize"


def test_parse_action_call_skill_structured():
    text = '{"skill":"summarize","args":{"text":"x"}}'
    parsed = parse_action_call(text)
    assert parsed is not None
    assert parsed.kind == "skill"
    assert parsed.name == "summarize"
    assert parsed.args == {"text": "x"}


def test_parse_action_call_skill_call_with_embedded_ts_fence():
    """Regression: extract_json_safe must not peel ```ts inside skill_call JSON strings."""
    text = (
        '{"type":"skill_call","skill":"code_generation","input":{'
        '"language":"typescript","code":"```ts\\n'
        "function getTasks(params: {status?: string, page?: number}): "
        'Promise<{items: Task[], total: number}> { return api.get(\'/api/tasks\'); }\\n'
        '```"}}'
    )
    from core.utils.json_utils import extract_json_safe

    cand = extract_json_safe(text)
    assert cand is not None
    assert '"skill":"code_generation"' in cand
    assert cand != "{status?: string, page?: number}"

    parsed = parse_action_call(text)
    assert parsed is not None
    assert parsed.kind == "skill"
    assert parsed.name == "code_generation"
    assert "getTasks" in str(parsed.args.get("code") or "")


def test_looks_like_pending_action_envelope():
    from core.harness.utils.execute_session import looks_like_pending_action_envelope

    assert looks_like_pending_action_envelope(
        '{"type":"skill_call","skill":"code_generation","input":{"code":"' + ("x" * 40) + '"}}'
    )
    assert not looks_like_pending_action_envelope(
        '{"title":"架构草稿","overview":"' + ("组件职责。" * 10) + '"}'
    )


@dataclass
class _SkillResult:
    output: object = None


class _EchoSkill:
    name = "echo_skill"

    def __init__(self):
        self.last_args = None

    async def execute(self, context, args):
        self.last_args = args
        return _SkillResult(output=args)


@dataclass
class _ToolResult:
    success: bool = True
    output: object = None
    error: Optional[str] = None


class _EchoTool:
    name = "echo"
    description = "echo tool"

    def __init__(self):
        self.last_args = None

    async def execute(self, args):
        self.last_args = args
        return _ToolResult(success=True, output=args)


@pytest.mark.asyncio
async def test_react_loop_executes_structured_tool_call():
    tool = _EchoTool()
    model = SimpleNamespace(_config=SimpleNamespace(temperature=0.0))
    model.generate = AsyncMock(return_value=SimpleNamespace(content="{\"tool\":\"echo\",\"args\":{\"a\":1}}"))

    loop = ReActLoop(model=model, tools=[tool], config=LoopConfig(max_steps=1))
    state = LoopState(current=LoopStateEnum.INIT, context={"task": "x", "messages": []})

    # only run one step
    result = await loop.run(state, LoopConfig(max_steps=1))
    assert result is not None
    assert result.final_state.context.get("tool_call", {}).get("tool") == "echo"
    # Strip session metadata keys injected by the harness
    actual = {k: v for k, v in (tool.last_args or {}).items() if not k.startswith("_")}
    assert actual == {"a": 1}


@pytest.mark.asyncio
async def test_react_loop_does_not_trigger_skill_by_substring():
    # reasoning contains skill name, but no SKILL/json marker => should not execute
    skill = _EchoSkill()
    model = SimpleNamespace(_config=SimpleNamespace(temperature=0.0))
    model.generate = AsyncMock(return_value=SimpleNamespace(content="I will use echo_skill to do it."))
    loop = ReActLoop(model=model, tools=[], skills=[skill], config=LoopConfig(max_steps=1))
    state = LoopState(current=LoopStateEnum.INIT, context={"task": "x", "messages": []})
    res = await loop.run(state, LoopConfig(max_steps=1))
    assert res is not None
    assert skill.last_args is None


@pytest.mark.asyncio
async def test_react_loop_executes_explicit_skill_call():
    os.environ["AIPLAT_APPROVALS_DISABLED"] = "true"
    try:
        skill = _EchoSkill()
        model = SimpleNamespace(_config=SimpleNamespace(temperature=0.0))
        model.generate = AsyncMock(return_value=SimpleNamespace(content='{"skill":"echo_skill","args":{"a":1}}'))
        loop = ReActLoop(model=model, tools=[], skills=[skill], config=LoopConfig(max_steps=1))
        state = LoopState(current=LoopStateEnum.INIT, context={"task": "x", "messages": []})
        res = await loop.run(state, LoopConfig(max_steps=1))
        assert res is not None
        # Strip session metadata keys injected by the harness
        actual = {k: v for k, v in (skill.last_args or {}).items() if not k.startswith("_")}
        assert actual == {"a": 1}
    finally:
        os.environ.pop("AIPLAT_APPROVALS_DISABLED", None)
