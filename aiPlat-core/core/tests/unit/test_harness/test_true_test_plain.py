"""true_test_plain 大白话映射。"""
from __future__ import annotations

from core.harness.execution.true_test_plain import (
    humanize_true_test_bug_title,
    humanize_true_test_fix,
    humanize_true_test_reason,
)


def test_humanize_no_platform_handler_reason():
    text = (
        "no_platform_handler:videosense_orchestrator; "
        "prompt_skill_skip_structured_asserts:videosense_orchestrator; "
        "no_platform_handler"
    )
    out = humanize_true_test_reason(text)
    assert "找不到可执行能力" in out
    assert "提示词技能" in out
    assert "no_platform_handler:" not in out


def test_humanize_unknown_platform_assert():
    out = humanize_true_test_reason(
        "",
        failures=[
            "unknown_platform_assert:platform.result.contains",
            "unknown_platform_assert:platform.result.contains",
        ],
    )
    assert "还不认识的检查" in out
    assert "unknown_platform_assert" not in out


def test_humanize_fix_platform_check():
    fix = humanize_true_test_fix(
        execution="platform_check",
        failures=["unknown_platform_assert:platform.result.contains"],
    )
    assert "测试用例" in fix or "平台" in fix
    assert "asserts/execution" not in fix


def test_humanize_fix_no_handler():
    fix = humanize_true_test_fix(
        skill="videosense_orchestrator",
        suggested="video_downloader",
        diagnostic="no_platform_handler",
    )
    assert "videosense_orchestrator" in fix
    assert "video_downloader" in fix
    assert "media_skill_handlers" not in fix
    assert "quality_gate" not in fix


def test_humanize_bug_title():
    assert "缺少可执行能力" in humanize_true_test_bug_title(
        "平台无 handler: videosense_orchestrator"
    )
    assert "TQ-004" in humanize_true_test_bug_title("测真未通过: TQ-004")


def test_humanize_pass_stage_evidence():
    ev = "stage:ingress:component_ok:data_form; stage:upload:skill_bound:video_downloader; wizard_io:ok"
    assert humanize_true_test_reason(ev) == "检查通过"
