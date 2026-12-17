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
