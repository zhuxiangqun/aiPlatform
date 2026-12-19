"""_resolve_claude_md_inject_mode — 写路径优先 + fail-closed。"""

from unittest.mock import patch

from core.harness.syscalls.llm import _resolve_claude_md_inject_mode


def test_skip_plus_write_forces_full():
    tc = {"skip_claude_md": True, "operation": "write_file"}
    assert _resolve_claude_md_inject_mode(tc) == "full"
    assert tc.get("rules_pack") == "full"


def test_skip_on_non_write_is_off():
    tc = {"skip_claude_md": True, "operation": "clarify"}
    assert _resolve_claude_md_inject_mode(tc) == "off"


def test_write_detect_raise_fail_closed_full():
    tc = {"skip_claude_md": True}

    def _boom(_tc):
        raise RuntimeError("detect failed")

    with patch(
        "core.harness.syscalls.llm._is_file_write_operation",
        side_effect=_boom,
    ):
        assert _resolve_claude_md_inject_mode(tc) == "full"


def test_non_write_default_slim():
    tc = {"operation": "clarify"}
    assert _resolve_claude_md_inject_mode(tc) == "slim"
    assert tc.get("rules_pack") == "slim"


def test_uses_file_output_is_write_full():
    tc = {"uses_file_output": True, "skip_claude_md": True}
    assert _resolve_claude_md_inject_mode(tc) == "full"
