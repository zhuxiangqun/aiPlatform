"""小朱高频错题金标：曾答错问句的确定性回归（平台答法规则 + 答链核对）。

来源：2026-12 对话中用户点「不对」的实况题；不跑真 LLM。
"""
from __future__ import annotations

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
    """交接态「四个去向该去哪」：平台规则念本屏首选去向。"""
    page = "本屏首选去向: 首选：点「去下一步」进入「选业务域」。打开交付计划只是回看。"
    q = (
        "这个画面有四个去向：打开交付计划、业务说明书、继续问题重构、去下一步。"
        "我到底应该去哪里为好？"
    )
    ans = try_answer_from_page_guides(q, page) or ""
    assert "去下一步" in ans and "选业务域" in ans
    assert "先核口径" not in ans
    assert ans.count("首选：点「去下一步」") == 1


def test_gold_diagnosis_report_not_short_circuited_by_guides():
    """「怎么看诊断报告」不再靠 hard 数组定稿（交给 Agent+地图）。"""
    page = "诊断报告在哪看: ③提交诊断后同页下方「诊断报告」卡片点展开。"
    assert try_answer_from_page_guides("怎么看诊断报告？", page) is None


def test_gold_diagnosis_pending_confirms_from_page_data():
    """有摘要 + 怎么做 → 定稿念条目；动作只出现地图真实 label。"""
    page = (
        "diagnosisPendingConfirmCount: 2\n"
        "diagnosisPendingConfirmSummary: 1) 痛点优先级是否与表单一致 | "
        "2) 现有系统与数据驻留要求\n"
        "顶栏按钮: ⚡ 智能澄清、提交诊断\n"
        '页面地图JSON:{"buttons":[{"label":"⚡ 智能澄清"},{"label":"提交诊断"}],'
        '"fields":[],"tabs":[],"dialogs":[]}'
    )
    q = "这些我应该怎么做？"
    ans = try_answer_from_page_guides(q, page) or ""
    assert "痛点优先级" in ans
    assert "数据驻留" in ans
    assert "⚡ 智能澄清" in ans
    assert "更新诊断" not in ans  # 地图未见则不硬写
    assert "§8" not in ans
    assert "本轮证据未见值" not in ans


def test_gold_diagnosis_pending_without_summary_is_none():
    """仅有 hasDiagnosisReport、无摘要 → 不定稿；无实况也不定稿。"""
    page = (
        "company_name: MTW-syu\n"
        "已有诊断报告: 是\n"
        "顶栏按钮: ⚡ 智能澄清、提交诊断\n"
        '页面地图JSON:{"buttons":[{"label":"⚡ 智能澄清"}],"fields":[],"tabs":[],"dialogs":[]}'
    )
    assert try_answer_from_page_guides("这些待确认我应该怎么做？", page) is None
    assert try_answer_from_page_guides("报告里的待确认事项怎么处理？", "company_name: x") is None


def test_gold_capability_gap_squad_incomplete():
    """拼组未齐 + 主缺口 → 定稿念缺席；指导≠代执行。"""
    page = (
        "本步主能力缺口: 本步主缺口：翻译（把症状译成可拆解、可排期、可验收的方案）；"
        "拼组认领摘要: 拼组未齐：缺工程席；"
        "三道接力健康: 接力断在：拼组；"
        "当前步过关标准: Profile 部署模式已填且与诚实锁一致"
    )
    ans = try_answer_from_page_guides("拼组缺哪一道？谁该写验收？", page) or ""
    assert "翻译教练" in ans
    assert "缺工程席" in ans
    assert "不代" in ans or "指导" in ans
    assert "验收" in ans


def test_gold_capability_gap_adoption_unseen():
    """采用未见证据 → 定稿诚实；无摘要不定稿。"""
    page = (
        "本步主能力缺口: 本步主缺口：交付（把原型做成别人敢用、能回滚的系统）；"
        "采用信号摘要: 未见采用证据（未选业务域）；"
        "采用上线诚实门: 禁宣称已上线/别人在用：未见采用证据（未选业务域）；"
        "三道接力健康: 接力断在：采用"
    )
    ans = try_answer_from_page_guides("采用了吗？有没有采用信号？能说已上线吗？", page) or ""
    assert "交付教练" in ans
    assert "未见采用" in ans
    assert "禁宣称已上线" in ans
    assert try_answer_from_page_guides("缺哪一道？", "company_name: x") is None


def test_gold_capability_gap_without_page_data_is_none():
    """无三道/拼组/采用实况 → 不定稿。"""
    assert try_answer_from_page_guides("缺哪一道？拼组齐了吗？", "company_name: x") is None


def test_gold_programmability_and_eval_gate():
    """可编程 + 无 Eval 警示 + 进场三问定稿。"""
    page = (
        "本步可编程性: 可编程性：可交 Agent（有工具·有状态·有反馈·可验证；须 Eval+权限边界）；"
        "场景Eval摘要: 未见场景 Eval（fde5）；"
        "可交Agent但无Eval警示: 本步标为可交 Agent，但未见场景 Eval（测试用例/指标）— 无刹车勿自称已自动化"
    )
    ans = try_answer_from_page_guides("本步可交 Agent 吗？什么叫变好？进场三问？", page) or ""
    assert "可交 Agent" in ans or "可编程" in ans
    assert "未见场景 Eval" in ans
    assert "允许知道什么" in ans
    assert "不代" in ans or "指导" in ans


def test_gold_ai_native_honesty_ontology_backprop():
    """三层未齐 + 诚实门 + 旁路 + 回灌 → 定稿禁宣称闭环。"""
    page = (
        "拼组认领摘要: 拼组未齐：缺结果签收席；"
        "AI-Native三层摘要: AI-Native三层未齐：缺控制层、服务层；"
        "CRM/ERP旁路边界: 旁路不替代：AI-Native 与 CRM/ERP 长期并存；"
        "AI-Native生产诚实门: 禁宣称AI-Native生产闭环：缺结果签收席、场景Eval、三层运行时；"
        "现场回灌摘要: 未见现场回灌草稿（Context/Tool/停人/可进生产）"
    )
    ans = try_answer_from_page_guides("能宣称 AI-Native 生产闭环吗？旁路替代 CRM 吗？", page) or ""
    assert "禁宣称" in ans
    assert "旁路不替代" in ans
    assert "结果签收" in ans
    assert "未见现场回灌" in ans or "回灌" in ans
    assert "不代" in ans or "指导" in ans


def test_gold_entry_three_questions_from_page_data():
    """进场三问有 pageData 摘要 → 定稿念实况，不另贴模板三问。"""
    page = (
        "本步可编程性: 可编程性：可交 Agent（有工具·有状态·有反馈·可验证）；"
        "进场三问摘要: 进场三问未齐：缺错到哪；"
        "可交Agent但三问未齐警示: 本步标为可交 Agent，但进场三问未齐— 有书面答案再进场"
    )
    ans = try_answer_from_page_guides("进场三问齐了吗？可交 Agent 吗？", page) or ""
    assert "进场三问未齐" in ans or "缺错到哪" in ans
    assert "书面答案" in ans or "三问" in ans
    assert "不代" in ans or "指导" in ans


def test_gold_field_obs_translation_warn():
    """翻译缺口 + 未见现场观察 → 定稿提醒坐旁边看。"""
    page = (
        "本步主能力缺口: 本步主缺口：翻译（把症状译成可拆解、可排期、可验收的方案）；"
        "现场观察摘要: 未见现场观察草稿（谁在哪做/绕开/痛点/验收句）；"
        "翻译缺现场观察警示: 本步主缺口是翻译，但未见现场观察— 先坐旁边看再写方案"
    )
    ans = try_answer_from_page_guides("绕开系统了吗？要不要先现场观察？", page) or ""
    assert "翻译" in ans
    assert "现场观察" in ans or "坐旁边" in ans
    assert "不代" in ans or "指导" in ans


def test_gold_diagnosis_pending_reads_zh_page_data_labels():
    """pageDataToText 中文标签 + 条目重叠也能定稿。"""
    page = (
        "诊断报告待确认条数: 2；"
        "诊断报告待确认摘要: 1) 痛点优先级是否与表单一致 | 2) 数据驻留；"
        "顶栏按钮: ⚡ 智能澄清\n"
        '页面地图JSON:{"buttons":[{"label":"⚡ 智能澄清"}],"fields":[],"tabs":[],"dialogs":[]}'
    )
    ans = try_answer_from_page_guides("痛点优先级怎么处理？", page) or ""
    assert "痛点优先级" in ans
    assert "数据驻留" in ans
    assert "⚡ 智能澄清" in ans
    assert "更新诊断" not in ans


def test_gold_sandbox_sim_seen_via_page_map_not_guides():
    """「沙盒推演」须由页面地图感知，不靠答法包硬编码。"""
    from core.apps.digital_human.service.analyze_page import analyze_page_map

    page = (
        '页面地图JSON:{"headings":["FDE 工作台"],'
        '"buttons":[{"label":"计划","zone":"toolbar"},'
        '{"label":"全体","zone":"toolbar"},'
        '{"label":"沙盒推演","zone":"toolbar"},'
        '{"label":"决策血缘","zone":"toolbar"},'
        '{"label":"蜂群推演","zone":"toolbar"}],'
        '"fields":[],"tabs":[],"dialogs":[]}\n'
        "顶栏按钮: 计划、全体、沙盒推演、决策血缘、蜂群推演"
    )
    q = "沙盒推演如何操作？"
    assert try_answer_from_page_guides(q, page) is None
    analysis = analyze_page_map(page, question=q)
    assert analysis.get("ok") is True
    labels = [str(b.get("label")) for b in (analysis.get("buttons") or [])]
    assert "沙盒推演" in labels
    assert any("沙盒推演" in str(s) for s in (analysis.get("suggestions") or []))


def test_gold_screen_howto_does_not_short_circuit():
    """「看不懂画面」不定稿。"""
    page = "推理路径怎么改: 画布下一跳保存。"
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
    # 诚实降级为通用无据文案（不再要求含「字段」口癖）
    assert "证据" in (out["final_answer"] or "") or "答不到" in (out["final_answer"] or "")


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
