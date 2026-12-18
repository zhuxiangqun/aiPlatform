"""小朱须消费 core 提示词工程 + ContextBus slim（防旁路回归）。"""
from __future__ import annotations

from core.apps.digital_human.prompts import register_digital_human_prompts
from core.apps.digital_human.service.answer_chain import AskSpec, format_ask_for_prompt
from core.apps.digital_human.service.consultant_context import build_consultant_domain_block
from core.harness.utils.prompt_loader import _DEFAULT_PROMPTS, _sync_resolve


def test_digital_human_prompts_registered():
    register_digital_human_prompts()
    for tid in (
        "dh-consult-turn-plan",
        "dh-consult-clarify",
        "dh-lookup-plan",
        "dh-answer-chain-ask",
        "dh-answer-audit-judge",
        "dh-answer-verify-retry",
    ):
        assert tid in _DEFAULT_PROMPTS
        body = _sync_resolve(
            tid,
            follow="",
            catalog="CAT",
            fields_block="F",
            question="Q",
            dialogue="D",
            page="P",
            page_summary="PS",
            ask_type="status",
            user_ask="原问",
            interpreted_ask="复述",
            focus_line="",
            type_extra="",
            stop_line="",
            tokens_line="",
            refetch_blob="摘",
            answer="答",
            gaps_body="缺字段",
            action_field="工厂如何停止",
            status_field="工厂状态一行",
        )
        assert isinstance(body, str) and body.strip()


def test_format_ask_for_prompt_uses_loader_skeleton():
    register_digital_human_prompts()
    block = format_ask_for_prompt(
        AskSpec(
            ask_type="status",
            user_ask="做到哪了",
            interpreted_ask="询问进度",
            evidence_focus=["应用工厂下一步"],
        )
    )
    assert "理解复述" in block
    assert "询问进度" in block
    assert "应用工厂下一步" in block
    assert "作答目标" not in block


def test_consultant_domain_block_records_without_raising():
    # 注入层可能空；只要走总线且不抛
    block = build_consultant_domain_block(tenant_id="default", route="/app/factory")
    assert isinstance(block, str)
    if block:
        assert "ContextBus slim" in block
        assert "不得盖过" in block
