"""小朱高频错题金标：曾答错问句的确定性回归（答法包 + 答链核对）。

来源：2026-12 对话中用户点「不对」的实况题；不跑真 LLM。
"""
from __future__ import annotations

import json

import pytest

from core.apps.digital_human.service.answer_chain import (
    apply_answer_verify_gate,
    run_verify_bundle,
    understand_ask,
)
from core.apps.digital_human.service.page_guides import (
    is_screen_howto_question,
    try_answer_from_page_guides,
)


def test_gold_where_to_go_handoff_prefers_next_not_delivery_plan():
    """交接态「四个去向该去哪」只推去下一步，禁止先核交付计划口径。"""
    guides = [
        {
            "id": "where_to_go",
            "hard": True,
            "when": ["去哪里", "为好", "去向"],
            "about": ["去向", "哪里", "下一步", "交付计划", "说明书", "问题重构", "去下一步"],
            "require_any": ["去哪", "为好", "去向", "应该去"],
            "answer_from": ["本屏首选去向"],
            "append": "有「本屏首选去向」只推那一条；打开交付计划只是回看。",
        }
    ]
    page = (
        "页面答法包: "
        + json.dumps(guides, ensure_ascii=False)
        + "；本屏首选去向: 首选：点「去下一步」进入「评估域」。打开交付计划只是回看。"
    )
    q = (
        "这个画面有四个去向：打开交付计划、业务说明书、继续问题重构、去下一步。"
        "我到底应该去哪里为好？"
    )
    ans = try_answer_from_page_guides(q, page) or ""
    assert "去下一步" in ans and "评估域" in ans
    assert "先核口径" not in ans
    assert ans.count("首选：点「去下一步」") == 1


def test_gold_diagnosis_report_stays_on_fde_page():
    """「怎么看诊断报告」须指本页卡片，禁止支到诊断与治理当主路径。"""
    guides = [
        {
            "id": "where_diagnosis_report",
            "hard": True,
            "when": ["怎么看", "哪里看", "在哪看"],
            "about": ["诊断报告", "诊断结果", "现场诊断"],
            "require_any": ["诊断报告", "诊断结果", "现场诊断"],
            "answer_from": ["诊断报告在哪看"],
            "append": "勿指路到诊断与治理。",
        }
    ]
    page = (
        "页面答法包: "
        + json.dumps(guides, ensure_ascii=False)
        + "；诊断报告在哪看: ③提交诊断后同页下方「诊断报告」卡片点展开。"
    )
    ans = try_answer_from_page_guides("怎么看诊断报告？", page) or ""
    assert "诊断报告」卡片" in ans
    assert "展开左侧各阶段" not in ans


def test_gold_screen_howto_does_not_hardcode_old_form_steps():
    """「看不懂画面」不得被软答法包背旧三步口令。"""
    soft = [
        {
            "id": "edit_reasoning_path",
            "when": ["怎么操作", "看不懂", "怎么改"],
            "about": ["推理路径", "路径"],
            "require_any": ["推理路径", "路径"],
            "answer_from": ["推理路径怎么改"],
            "append": "背稿三下操作。",
        }
    ]
    page = (
        "页面答法包: "
        + json.dumps(soft, ensure_ascii=False)
        + "；推理路径怎么改: 画布下一跳保存。"
    )
    q = "这个画面怎么操作？（推理路径）看不懂画面内容"
    assert is_screen_howto_question(q)
    assert try_answer_from_page_guides(q, page) is None


def test_gold_field_question_blocks_concept_essay():
    """字段题若答成对象科普，强制核对须挡下并给诚实降级。"""
    bad = "知识图需要对象清单，理清谁属于谁和业务对象关系即可。"
    evidence = "类必填字段:\n- Seeker: seeker_id, name, phone"
    out = apply_answer_verify_gate(
        question="文档里需要什么字段的数据？",
        answer=bad,
        page_data="从文档生成；知识图",
        evidence=evidence,
        retry_answer="还是对象清单就行",
    )
    assert out["ok"] is False
    assert out["used_fallback"] is True
    assert "字段" in (out["final_answer"] or "")


def test_gold_field_question_passes_with_field_names():
    """字段题点名必填字段名则核对通过。"""
    good = "求职者必填：seeker_id、name、phone；先对齐表头再上传。"
    evidence = "required_fields seeker_id name phone"
    out = apply_answer_verify_gate(
        question="实体资料要什么字段",
        answer=good,
        evidence=evidence,
    )
    assert out["ok"] is True
    assert out["final_answer"] == good


def test_gold_verify_retry_accepts_second_draft():
    """首轮失败、重试稿补上字段名 → 采用重试稿。"""
    evidence = "required_fields seeker_id name"
    out = apply_answer_verify_gate(
        question="要什么字段",
        answer="就是对象清单关系",
        evidence=evidence,
        retry_answer="必填字段：seeker_id、name。",
    )
    assert out["ok"] is True
    assert out["retried"] is True
    assert "seeker_id" in out["final_answer"]


@pytest.mark.parametrize(
    "question,ask_type",
    [
        ("我到底应该去哪里为好？下一步", "next_step"),
        ("怎么看诊断报告", "howto"),
        ("文档里需要什么字段", "fields"),
    ],
)
def test_gold_understand_ask_types(question: str, ask_type: str):
    """高频错题意图粗分稳定。"""
    # next_step 线索优先于 howto
    if "下一步" in question:
        assert understand_ask(question).ask_type == "next_step"
    else:
        assert understand_ask(question, "知识图；从文档生成").ask_type == ask_type


def test_gold_run_verify_bundle_surface():
    """Skill 入口字段与 gate 一致。"""
    bad = run_verify_bundle(
        question="要什么字段",
        answer="对象清单就够了",
        evidence="seeker_id name",
    )
    assert bad["ok"] is False
    assert bad["retry_hint"]
    assert bad["fallback"]
