from dataclasses import dataclass


@dataclass
class _DummyTool:
    name: str
    description: str


def test_empty_tools_desc_is_blank_catalog():
    """空 tool_whitelist：tools_desc 为空串，不写「不可用」占位句。"""
    from core.harness.execution.loop import ReActLoop

    loop = ReActLoop(tools=[])
    text, stats = loop._build_tools_desc()  # type: ignore[attr-defined]
    assert text == ""
    assert "No tools available" not in text
    assert "No open tools" not in text
    assert stats["tools_total"] == 0


def test_prompt_assembler_empty_tools_omits_tools_section():
    """空 tools_desc：整段 Available tools 省略；只靠 Available skills 清单决策。"""
    from core.harness.assembly.prompt_assembler import MessageFormatter

    msgs = MessageFormatter().build_react_reasoning_messages(
        task="t",
        history="",
        tools_desc="",
        skills_desc="- analyze_page: page map",
        observation="",
    )
    assert len(msgs) == 1
    assert msgs[0]["role"] == "user"
    body = msgs[0]["content"]
    assert "Available tools:" not in body
    assert "Available skills:" in body
    assert "analyze_page" in body
    assert "skill_call" in body
    assert "No tools available" not in body
    assert "No open tools" not in body


def test_format_react_capability_blocks_legacy_placeholder_as_empty():
    from core.harness.utils.prompt_loader import format_react_capability_blocks

    tools_block, skills_block = format_react_capability_blocks(
        "No tools available", "- analyze_page: page map",
    )
    assert tools_block == ""
    assert "Available skills:" in skills_block
    assert "analyze_page" in skills_block


def test_tools_desc_budget_always_includes_tool_search(monkeypatch):
    # Force truncation so only the first tool fits.
    monkeypatch.setenv("AIPLAT_TOOL_DESC_PER_TOOL_MAX_CHARS", "200")

    # Make total budget small but still enough to include one line + newline.
    # The loop sorts with tool_search first.
    monkeypatch.setenv("AIPLAT_TOOLS_DESC_MAX_CHARS", "80")

    from core.harness.execution.loop import ReActLoop

    tools = [
        _DummyTool(name="z_big_tool", description="x" * 200),
        _DummyTool(name="tool_search", description="search tools"),
        _DummyTool(name="a_other", description="y" * 200),
    ]
    loop = ReActLoop(tools=tools)

    text, stats = loop._build_tools_desc()  # type: ignore[attr-defined]
    assert "- tool_search:" in text
    assert "tools hidden" in text
    assert stats["tools_hidden"] > 0


def test_tools_desc_per_tool_truncation(monkeypatch):
    monkeypatch.setenv("AIPLAT_TOOL_DESC_PER_TOOL_MAX_CHARS", "30")
    monkeypatch.setenv("AIPLAT_TOOLS_DESC_MAX_CHARS", "4000")

    from core.harness.execution.loop import ReActLoop

    tools = [
        _DummyTool(name="tool_search", description="search tools"),
        _DummyTool(name="big", description="0123456789" * 20),
    ]
    loop = ReActLoop(tools=tools)
    text, stats = loop._build_tools_desc()  # type: ignore[attr-defined]
    assert "…(truncated)" in text
    assert stats["tools_truncated"] >= 1
