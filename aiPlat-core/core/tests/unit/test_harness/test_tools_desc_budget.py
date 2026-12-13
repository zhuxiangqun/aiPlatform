from dataclasses import dataclass


@dataclass
class _DummyTool:
    name: str
    description: str


def test_empty_tools_desc_points_to_skills_not_unavailable():
    """空 tool_whitelist 不得写 No tools available（模型会误拒调 Skill）。"""
    from core.harness.execution.loop import ReActLoop

    loop = ReActLoop(tools=[])
    text, stats = loop._build_tools_desc()  # type: ignore[attr-defined]
    assert "No tools available" not in text
    assert text.lstrip().startswith("No open tools")
    assert "skill_call" in text
    assert "unavailable" in text.lower()
    assert stats["tools_total"] == 0


def test_prompt_assembler_empty_tools_skips_browser_assistant():
    """空 whitelist 文案不算 has_tools，不注入 browser-assistant。"""
    from core.harness.assembly.prompt_assembler import MessageFormatter

    empty_msg = (
        "No open tools (tool_whitelist empty). "
        "Evidence/actions: call skills under Available skills via skill_call. "
        "Do NOT claim tools or skills are unavailable."
    )
    msgs = MessageFormatter().build_react_reasoning_messages(
        task="t",
        history="",
        tools_desc=empty_msg,
        skills_desc="- analyze_page: page map",
        observation="",
    )
    assert len(msgs) == 1
    assert msgs[0]["role"] == "user"
    assert "skill_call" in msgs[0]["content"]
    assert "empty tools still allows skill_call" in msgs[0]["content"]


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

