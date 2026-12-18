"""小朱须走进 MemoryManager Working + session 标准链（压缩/组装前提）。"""
from __future__ import annotations

import inspect

import pytest

from core.apps.digital_human.service.trajectory_collector import (
    _mirror_turn_to_working_memory,
    collect_turn,
)
from core.apps.digital_human.service.voice_pipeline import (
    _payload_dialogue_for_session,
    _working_memory_has_session,
)
from core.harness.execution.loop import inference as inference_mod
from core.harness.memory.manager import get_memory_manager


def test_inference_build_context_passes_session_id():
    src = inspect.getsource(inference_mod)
    assert "session_id=state.context.get(\"session_id\")" in src or (
        "session_id" in src and "state.context.get" in src and "build_context" in src
    )
    # 紧邻 build_context 调用须带 session_id=
    assert "build_context(" in src
    idx = src.index("build_context(")
    chunk = src[idx : idx + 350]
    assert "session_id=" in chunk


def test_collect_turn_mirrors_working_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "core.apps.digital_human.service.trajectory_collector._TRAJ_DIR",
        tmp_path,
    )
    monkeypatch.setenv("AIPLAT_TRAJECTORY_DIR", str(tmp_path))
    sid = "dh_mem_wire_test_1"
    mgr = get_memory_manager()
    # 清掉本会话旧消息（若有）
    before = len(mgr._working.get_context(session_id=sid) or [])
    collect_turn(sid, "user", "你好小朱", tenant_id="default")
    collect_turn(sid, "assistant", "你好，我在。", tenant_id="default")
    after = mgr._working.get_context(session_id=sid) or []
    assert len(after) >= before + 2
    roles = [m.get("role") for m in after[-2:]]
    assert "user" in roles and "assistant" in roles


def test_mirror_helper_skips_empty():
    _mirror_turn_to_working_memory(
        session_id="", role="user", content="x", tenant_id="default"
    )
    _mirror_turn_to_working_memory(
        session_id="s", role="user", content="", tenant_id="default"
    )


def test_payload_dialogue_dedupes_when_working_present(monkeypatch):
    monkeypatch.setattr(
        "core.apps.digital_human.service.voice_pipeline._working_memory_has_session",
        lambda _sid: True,
    )
    out = _payload_dialogue_for_session(
        session_id="s1",
        tenant_id="default",
        dialogue_early="很长" * 300,
    )
    assert len(out) <= 401
    out2 = _payload_dialogue_for_session(
        session_id="s1", tenant_id="default", dialogue_early=""
    )
    assert out2 == ""


def test_working_probe_false_for_unknown_session():
    assert _working_memory_has_session("") is False


@pytest.mark.asyncio
async def test_decide_consult_turn_plan_accepts_session_id():
    from core.apps.digital_human.service.consult_turn_plan import decide_consult_turn_plan

    async def _fake(_prompt: str):
        return {
            "content": (
                '{"action":"proceed","ask_type":"other","sources":["page_data"],'
                '"interpreted_ask":"测试","evidence_focus":[],"reason":"t"}'
            )
        }

    plan = await decide_consult_turn_plan(
        "测试一下",
        page_data="",
        llm_generate=_fake,
        session_id="dh_sess_plan",
    )
    assert plan.action == "proceed"
