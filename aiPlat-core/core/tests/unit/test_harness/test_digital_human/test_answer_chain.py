"""answer_chain：理解意图与结构核对（字段 token / DOM label）。"""
from __future__ import annotations

from core.apps.digital_human.service.answer_chain import (
    honesty_fallback,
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
