"""answer_chain：理解意图与结构核对（字段 token / DOM label）。"""
from __future__ import annotations

from core.apps.digital_human.service.answer_chain import (
    honesty_fallback,
    is_page_analysis_leak,
    run_verify_bundle,
    understand_ask,
    verify_answer,
)


def test_understand_ask_fields_intent():
    spec = understand_ask("文档里需要什么字段的数据？", "从文档生成；知识图")
    assert spec.ask_type == "fields"
    assert spec.need_domain_schema is True


def test_verify_blocks_answer_without_field_tokens():
    spec = understand_ask("要什么字段", "")
    spec.evidence_field_tokens = ["seeker_id", "name", "phone"]
    ok, gaps = verify_answer(
        "知识图需要对象清单，理清谁属于谁和业务对象关系即可。",
        spec,
        evidence="类必填字段:\n- Seeker: seeker_id, name, phone",
    )
    assert ok is False
    assert gaps


def test_verify_passes_when_field_names_present():
    spec = understand_ask("要什么字段", "")
    spec.evidence_field_tokens = ["seeker_id", "name"]
    ok, gaps = verify_answer(
        "求职者必填：seeker_id、name；先对齐表头再上传。",
        spec,
        evidence="seeker_id name",
    )
    assert ok is True
    assert gaps == []


def test_understand_ask_menu_nav_create_team():
    """「在哪里创建团队」勿锁本页 facts，须覆盖菜单/Teams。"""
    spec = understand_ask("在哪里创建团队？", "团队配置 Agent 研发团队（默认）")
    assert spec.ask_type == "howto"
    assert spec.need_page_facts is False
    assert "菜单" in (spec.must_cover_hints or [])
    assert "Teams" in (spec.must_cover_hints or [])


def test_verify_howto_requires_dom_label():
    spec = understand_ask("这个画面怎么点", "页面地图JSON")
    assert spec.ask_type == "howto"
    page = "标题:知识图；按钮: 从文档生成、保存"
    ok, gaps = verify_answer(
        "请在本页操作相关功能即可。",
        spec,
        evidence=page,
    )
    assert ok is False
    assert gaps
    ok2, _ = verify_answer(
        "点「从文档生成」上传资料。",
        spec,
        evidence=page,
    )
    assert ok2 is True


def test_run_verify_bundle_and_fallback():
    out = run_verify_bundle(
        question="实体资料要什么字段",
        answer="就是对象清单",
        evidence="required_fields seeker_id name",
    )
    assert out["ask_type"] == "fields"
    assert out["ok"] is False
    assert out["fallback"]
    assert "证据" in honesty_fallback(understand_ask("要什么字段", ""))


def test_is_page_analysis_leak_detects_dump():
    dump = (
        "【析页结果】\n仅根据问时 DOM 页面地图\n"
        "标题：新建应用\n建议动作：可点「通知中心」\n反模式：禁止臆造"
    )
    assert is_page_analysis_leak(dump) is True
    assert is_page_analysis_leak("点「开始构建」进入流水线。") is False


def test_verify_rejects_page_analysis_leak_as_final_answer():
    spec = understand_ask("下一步应该做什么", "")
    assert spec.ask_type == "next_step"
    page_map = {
        "buttons": [
            {"label": "通知中心", "zone": "toolbar"},
            {"label": "开始构建", "zone": "main"},
        ]
    }
    leak = (
        "【析页结果】\n建议动作：可点「通知中心」\n"
        "标题：新建应用；按钮：通知中心、开始构建"
    )
    ok, gaps = verify_answer(leak, spec, evidence="", page_map=page_map)
    assert ok is False
    assert gaps and "析页" in gaps[0]


def test_verify_next_step_rejects_toolbar_only():
    spec = understand_ask("下一步应该做什么", "")
    page_map = {
        "buttons": [
            {"label": "通知中心", "zone": "toolbar"},
            {"label": "开始构建", "zone": "main"},
        ]
    }
    ok, gaps = verify_answer(
        "可以点「通知中心」看看有没有新消息。",
        spec,
        evidence="",
        page_map=page_map,
    )
    assert ok is False
    assert gaps
    ok2, _ = verify_answer(
        "还在新建草稿，下一步点「开始构建」。",
        spec,
        evidence="",
        page_map=page_map,
    )
    assert ok2 is True


def test_understand_ask_status_degree():
    spec = understand_ask("这个应用做到什么程度啦", "")
    assert spec.ask_type == "status"


def test_understand_ask_status_cues_state_and_stuck():
    assert understand_ask("现在处于什么状态？", "").ask_type == "status"
    assert understand_ask("现在系统在做什么？", "").ask_type == "status"
    assert understand_ask("测试经理怎么一直在运行，是卡住了吗？", "").ask_type == "status"


def test_understand_ask_stop_howto():
    spec = understand_ask("如何终止？", "")
    assert spec.ask_type == "howto"
    assert any("终止" in h or "停止" in h for h in spec.must_cover_hints)


def test_honesty_fallback_stop_does_not_only_list_buttons():
    spec = understand_ask("如何终止？", "")
    page_map = {
        "buttons": [
            {"label": "开始构建", "zone": "main"},
            {"label": "全部清空", "zone": "main"},
            {"label": "🔄 重新构建", "zone": "main"},
        ]
    }
    text = honesty_fallback(
        spec,
        evidence="工厂如何停止: 本页无「终止/取消」专用钮；暂停可点「🔄 重新构建」",
        page_map=page_map,
    )
    assert "终止" in text or "停止" in text or "重新构建" in text
    assert "可见控件包括" not in text


def test_verify_rejects_invented_gate_lore():
    """门槛数字未落在证据字段时不过闸（结构检测，非写死 20/0.8）。"""
    from core.apps.digital_human.service.answer_chain import verify_answer

    spec = understand_ask("现在处于什么状态？", "")
    ok, gaps = verify_answer(
        "当前卡在测试经理，需有效 hop N≥20 且成功率≥0.8 才能继续。",
        spec,
        evidence=(
            "工厂状态一行: 项目3|跑中0|完成1|暂停2|失败0；"
            "当前 hop 实况: 有效 hop N=12 · 成功率 50%；"
            "应用工厂下一步: 可打开详情查看阶段产出"
        ),
    )
    assert not ok
    assert any("对题闸" in g or "门槛" in g for g in gaps)


def test_verify_rejects_gate_lore_even_when_polluted_evidence():
    """门槛只在次要字段、动作字段无该数字 → 错字段不过闸。"""
    from core.apps.digital_human.service.answer_chain import verify_answer

    spec = understand_ask("这个应用已经做到哪一步啦？", "")
    ev = (
        "工厂状态一行: 项目3|跑中0|完成1|暂停2|失败0|部署0；"
        "当前 hop 实况: 尚无 hop 样本；"
        "当前卡住原因: 继续有效 hop 至 N≥20、成功率≥0.8；"
        "应用工厂下一步: 人审暂停：先「✅ 审批通过」放行测试经理产出"
    )
    ok, gaps = verify_answer(
        "停在测试经理，卡点是继续有效 hop 至 N≥20、成功率≥0.8。下一步点从此阶段续跑。",
        spec,
        evidence=ev,
    )
    assert not ok
    assert any("对题闸" in g or "应用工厂下一步" in g for g in gaps)


def test_verify_status_must_align_action_field_not_only_resume():
    """有「应用工厂下一步」时，只推续跑且不对齐该字段 → 不过闸。"""
    from core.apps.digital_human.service.answer_chain import verify_answer

    spec = understand_ask("智能视频内容理解工具做到哪了？", "")
    ok, gaps = verify_answer(
        "暂停在测试经理。下一步点「从此阶段续跑」。",
        spec,
        evidence=(
            "当前项目阶段: paused；当前卡住阶段: 测试经理；"
            "当前 hop 实况: 尚无 hop 样本；"
            "应用工厂下一步: 人审暂停：先「✅ 审批通过」放行"
        ),
    )
    assert not ok
    assert any("对题闸" in g or "应用工厂下一步" in g for g in gaps)


def test_verify_status_passes_when_aligned_to_action_field():
    """答文对齐「应用工厂下一步」字段值即可过闸（不写死按钮文案）。"""
    from core.apps.digital_human.service.answer_chain import verify_answer

    spec = understand_ask("智能视频内容理解工具做到哪了？", "")
    ok, gaps = verify_answer(
        "还没做完：人审暂停在测试经理（跑中0、暂停中）。"
        "下一步在测试经理产出上点「✅ 审批通过」放行，不要只点续跑。",
        spec,
        evidence=(
            "工厂状态一行: 项目3|跑中0|完成1|暂停2|失败0；"
            "当前卡住阶段: 测试经理；当前 hop 实况: 尚无 hop 样本；"
            "应用工厂下一步: 人审暂停：先「✅ 审批通过」放行测试经理产出"
        ),
    )
    assert ok, gaps


def test_verify_respects_evidence_focus_from_understanding():
    """有 evidence_focus 时须对齐勾选字段，不能只念次要门槛。"""
    from core.apps.digital_human.service.answer_chain import AskSpec, verify_answer

    spec = AskSpec(
        ask_type="status",
        user_ask="智能视频做到哪了？",
        interpreted_ask="询问该应用当前阶段与下一步",
        evidence_focus=["应用工厂下一步", "工厂状态一行"],
        need_page_facts=True,
    )
    ev = (
        "工厂状态一行: 项目3|跑中0|完成1|暂停2；"
        "当前卡住原因: 继续有效 hop 至 N≥20、成功率≥0.8；"
        "应用工厂下一步: 人审暂停：先「✅ 审批通过」放行"
    )
    bad, gaps = verify_answer(
        "卡点是 N≥20 与成功率≥0.8，下一步续跑。",
        spec,
        evidence=ev,
    )
    assert not bad
    assert any("对题闸" in g or "evidence_focus" in g or "门槛" in g for g in gaps)
    ok, gaps2 = verify_answer(
        "工厂状态：跑中0、暂停2。下一步：人审暂停，先「✅ 审批通过」放行。",
        spec,
        evidence=ev,
    )
    assert ok, gaps2


def test_verify_stop_passes_with_factory_stop_hint():
    """终止题念无终止钮/重新构建即可过闸，不必点名开始构建。"""
    from core.apps.digital_human.service.answer_chain import verify_answer

    spec = understand_ask("如何终止？", "")
    page_map = {
        "buttons": [
            {"label": "开始构建", "zone": "main"},
            {"label": "全部清空", "zone": "main"},
            {"label": "🔄 重新构建", "zone": "main"},
        ]
    }
    ok, gaps = verify_answer(
        "本页未见终止专用钮；暂停时可点「🔄 重新构建」续跑，全部清空会删项目。",
        spec,
        evidence="工厂如何停止: 本页无「终止/取消」专用钮；暂停可点重新构建",
        page_map=page_map,
    )
    assert ok, gaps


def test_run_verify_bundle_honors_locked_ask_spec():
    """锁定 AskSpec 优先于规则粗判，避免与 turn_plan 打架。"""
    from core.apps.digital_human.service.answer_chain import AskSpec

    locked = AskSpec(
        ask_type="status",
        user_ask="做到什么程度下一步做什么",
        need_page_facts=True,
    )
    page_map = {
        "buttons": [
            {"label": "通知中心", "zone": "toolbar"},
            {"label": "开始构建", "zone": "main"},
        ]
    }
    out = run_verify_bundle(
        question="做到什么程度下一步做什么",
        answer="草稿未构建，下一步点「开始构建」。",
        page_map=page_map,
        ask_spec=locked,
    )
    assert out["ask_type"] == "status"
    assert out["ok"] is True


def test_bind_consultant_required_skills_reads_agent_md():
    from core.apps.digital_human.service.voice_pipeline import (
        _read_agent_required_skills,
        bind_consultant_required_skills,
    )

    names = _read_agent_required_skills("platform_consultant")
    assert "analyze_page" in names
    assert "query_platform_knowledge" in names
    assert "answer_verify" in names

    class _Fake:
        def __init__(self) -> None:
            self._skills = []

        def add_skill(self, sk) -> None:
            self._skills.append(sk)

        def get_skills(self):
            return list(self._skills)

    agent = _Fake()
    bound = bind_consultant_required_skills(agent, agent_id="platform_consultant")
    assert isinstance(bound, list)
    assert all(n in names for n in bound)
