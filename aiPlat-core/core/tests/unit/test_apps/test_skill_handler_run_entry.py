"""handler.py 仅有 run() 时须真实执行，禁止掉进 prompt 踩 LLMResult.model。"""
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

from core.apps.skills.registry import (
    _GenericSkill,
    _llm_result_model_name,
    _resolve_handler_entry,
)
from core.harness.interfaces import SkillConfig
from core.harness.syscalls.llm import LLMResult


def test_resolve_handler_entry_prefers_execute_then_run():
    mod_exec = SimpleNamespace(execute=lambda p: {"via": "execute"}, run=lambda p: {"via": "run"})
    assert _resolve_handler_entry(mod_exec)(None)["via"] == "execute"
    mod_run = SimpleNamespace(run=lambda p: {"ok": True})
    assert _resolve_handler_entry(mod_run) is mod_run.run
    assert _resolve_handler_entry(SimpleNamespace()) is None


def test_llm_result_model_name_reads_model_name():
    r = LLMResult(content="x", model_name="demo-model")
    assert _llm_result_model_name(r) == "demo-model"
    assert _llm_result_model_name(SimpleNamespace(model="legacy")) == "legacy"


def test_llm_result_model_alias_no_attribute_error():
    """正式字段 model_name；.model/.usage 须可访问，否则顾问工具链 AttributeError。"""
    r = LLMResult(
        content="ok",
        model_name="qwen-demo",
        input_tokens=2,
        output_tokens=3,
        tokens_used=5,
    )
    assert r.model == "qwen-demo"
    assert r.get("model") == "qwen-demo"
    assert r.usage["total_tokens"] == 5
    assert r.usage["prompt_tokens"] == 2



def test_analyze_page_handler_run_does_not_attribute_error_on_llmresult():
    """workspace analyze_page 只有 run()；execute 须走 handler，不得 access response.model。"""
    root = Path(__file__).resolve().parents[3]
    skill_dir = root / "workspace_seeds" / "skills" / "analyze_page"
    assert (skill_dir / "handler.py").is_file()
    cfg = SkillConfig(
        name="analyze_page",
        description="析页",
        metadata={
            "execution_type": "handler",
            "filesystem": {"skill_dir": str(skill_dir)},
            "handler_path": str(skill_dir / "handler.py"),
        },
    )
    skill = _GenericSkill(cfg)
    page = (
        '页面地图JSON:{"headings":["评估"],'
        '"buttons":[{"label":"⚡ 智能澄清","zone":"main"}],'
        '"fields":[],"tabs":[],"dialogs":[]}'
    )
    # 为什么：CI 用 3.10+ 时 MainThread 无默认 loop；禁止 get_event_loop().run_until_complete
    out = asyncio.run(
        skill.execute(
            context={},
            params={"page_data": page, "question": "智能澄清做什么"},
        )
    )
    assert out.success is True, out.error
    assert out.metadata.get("handler_executed") is True
    assert isinstance(out.output, dict)
    text = str(out.output.get("text") or "")
    assert text.startswith("【析页结果】") or "未见" in text or "智能澄清" in text
    # 禁止把 buttons/fields 整包当顶层答文（曾导致小朱 dump JSON）
    assert "buttons" not in out.output
    assert isinstance(out.output.get("analysis"), dict)
