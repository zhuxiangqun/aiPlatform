"""P0-1/P0-2 数字人管线修复测试 — registry 单例解析 + ASR segment 拼接 + profile 应用。

背景（分析报告 2026-08-21）：
  - P0-1: voice_pipeline 用 integration.get_agent_registry（DI 解析 TypeError → 空实例）
          → materials_chat 永远取不到 → 回答退化为 echo。修复: 改用 discovery 单例 + 直接创建兜底。
  - P0-2: transcribe 对 List[Dict] 结果用 str() → 输出垃圾文本。修复: 按 segment 拼接。
  - P1-1: digital_human profile 未应用。修复: generate_answer 入口 set_profile_override。
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

import pytest

from core.apps.digital_human.service.voice_pipeline import transcribe


@pytest.fixture(autouse=True)
def _ensure_asyncio_loop():
    """integration import creates EventBus Queue — needs a loop on Py3.9."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            raise RuntimeError("closed")
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    yield


# ═══════════════════════════════════════════════════════════
# P0-2: ASR 转写 segment 拼接
# ═══════════════════════════════════════════════════════════

class FakeWhisperList:
    """模拟 InfraAudioAdapter.transcribe 返回 List[Dict]（真实返回类型）。"""

    def __init__(self, segments):
        self._segments = segments

    def transcribe(self, path):
        return self._segments


def test_transcribe_joins_segments(monkeypatch):
    """List[Dict] segment → 按顺序拼接文本，而非 str(list) 垃圾。"""
    fake = FakeWhisperList([
        {"start_ms": 0, "end_ms": 1200, "text": "你好小朱"},
        {"start_ms": 1200, "end_ms": 2000, "text": "帮我查一下合同"},
    ])

    async def fake_get_whisper():
        return fake

    monkeypatch.setattr("core.apps.digital_human.service.voice_pipeline._get_whisper", fake_get_whisper)
    text = asyncio.run(transcribe(b"fake-audio-bytes"))
    assert text == "你好小朱帮我查一下合同"
    assert not text.startswith("[{")  # 不再是 list repr


def test_transcribe_dict_fallback(monkeypatch):
    """旧式 dict 返回（{text: ...}）仍兼容。"""
    class FakeWhisperDict:
        def transcribe(self, path):
            return {"text": "旧式结果", "language": "zh"}

    async def fake_get_whisper():
        return FakeWhisperDict()

    monkeypatch.setattr("core.apps.digital_human.service.voice_pipeline._get_whisper", fake_get_whisper)
    assert asyncio.run(transcribe(b"x")) == "旧式结果"


def test_transcribe_empty_segments(monkeypatch):
    async def fake_get_whisper():
        return FakeWhisperList([])

    monkeypatch.setattr("core.apps.digital_human.service.voice_pipeline._get_whisper", fake_get_whisper)
    assert asyncio.run(transcribe(b"x")) == ""


# ═══════════════════════════════════════════════════════════
# P0-1: registry 解析走 discovery 单例
# ═══════════════════════════════════════════════════════════

def test_generate_answer_uses_discovery_registry(monkeypatch):
    """generate_answer 必须从 integration 入口解析（其内部已是 discovery 单例），且不直导 apps。"""
    import inspect
    from core.apps.digital_human.service import voice_pipeline
    src = inspect.getsource(voice_pipeline)
    # 不应直导 core.apps（harness→apps 边界）
    assert "from core.apps.agents import" not in src
    assert "from core.harness.integration import get_agent_registry" in src
    assert "from core.api.core_facade import create_agent" in src  # 兜底经 facade


def test_integration_registry_is_discovery_singleton(monkeypatch):
    """P0-1 根因修复验证: integration.get_agent_registry 现在返回 discovery 单例（非空实例）。"""
    from core.harness.integration import get_agent_registry as di_get
    from core.apps.agents import get_agent_registry as app_get
    assert di_get() is app_get()


def test_generate_answer_direct_creation_fallback(monkeypatch):
    """registry 无顾问时用 materials_chat；注入实况简报；TTS 默认关闭。"""
    from core.apps.digital_human.service import voice_pipeline

    captured = {}

    class FakeAgent:
        async def execute(self, ctx):
            captured["ctx"] = ctx
            from core.harness.interfaces import AgentResult
            return AgentResult(success=True, output={"answer": "真AI回答"})

    class FakeRegistry:
        def get(self, name):
            if name == "materials_chat":
                return FakeAgent()
            return None

    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(
        "core.apps.digital_human.service.platform_status_brief.build_platform_status_brief",
        lambda **kw: "=== 平台实况简报 ===\n工作区 Agent (0): (空)",
    )

    answer, audio = asyncio.run(voice_pipeline.generate_answer("你好，介绍一下系统"))
    assert answer == "真AI回答"
    assert audio == b""
    assert "平台实况简报" in captured["ctx"].variables.get("message", "")
    assert captured["ctx"].variables.get("_consultant_agent") == "materials_chat"


def test_generate_answer_prefers_platform_consultant(monkeypatch):
    """优先使用 platform_consultant，且注入实况简报。"""
    from core.apps.digital_human.service import voice_pipeline

    captured = {}

    class FakeConsultant:
        async def execute(self, ctx):
            captured["ctx"] = ctx
            from core.harness.interfaces import AgentResult
            return AgentResult(success=True, output={"answer": "走应用工厂"})

    class FakeRegistry:
        def get(self, name):
            if name == "platform_consultant":
                return FakeConsultant()
            return None

    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(
        "core.apps.digital_human.service.platform_status_brief.build_platform_status_brief",
        lambda **kw: "=== 平台实况简报 ===\n工作区 Agent (1): factory_agent",
    )

    answer, audio = asyncio.run(voice_pipeline.generate_answer("设备报修怎么建"))
    assert answer == "走应用工厂"
    assert audio == b""
    msg = captured["ctx"].variables.get("message", "")
    assert captured["ctx"].variables.get("_consultant_agent") == "platform_consultant"
    assert captured["ctx"].variables.get("_skip_claude_md") is True
    assert captured["ctx"].variables.get("_coding_policy_profile") == "off"
    assert "factory_agent" in msg
    assert msg.startswith("设备报修怎么建")
    assert msg.index("设备报修怎么建") < msg.index("平台实况简报")
    assert "=== 事实链" in msg
    assert "平台实况简报" in msg


def test_rewrite_empty_model_answer():
    from core.apps.digital_human.service.voice_pipeline import (
        _NO_MODEL_USER_MSG,
        _rewrite_empty_model_answer,
    )
    assert _rewrite_empty_model_answer("No model available") == _NO_MODEL_USER_MSG
    assert _rewrite_empty_model_answer("走应用工厂") == "走应用工厂"


def test_strip_consultant_cot_keeps_final_reply():
    from core.apps.digital_human.service.voice_pipeline import _strip_consultant_cot

    dumped = """### 步骤1：分析问题约束

用户问画面功能，但没有提供截图。

### 步骤2：可能的解读角度

1. 没发图 2. 当前页

### 步骤4：结论

---

**`/workspace/agents` — Agent 工作区**

这个画面用来管理工作区里的 Agent 资产。
"""
    out = _strip_consultant_cot(dumped)
    assert "步骤1" not in out
    assert "可能的解读" not in out
    assert "/workspace/agents" in out
    assert "Agent 资产" in out
    assert _strip_consultant_cot("这个页面用来新建 Agent。") == "这个页面用来新建 Agent。"

    # 模型常写「### 结论」而不是「步骤4：结论」——必须剥掉前面推理
    plain_cot = """### 步骤1：分析问题关键约束
- 用户要生成 FDE。
### 步骤2：可能的回答角度
1. 点生成计划
### 步骤3：比较取舍
- 方案2 最优
### 结论
就在当前页：先选客户，再粘贴需求，然后点「生成计划」。不用先跑诊断。
"""
    plain = _strip_consultant_cot(plain_cot)
    assert "步骤1" not in plain
    assert "可能的回答角度" not in plain
    assert "比较取舍" not in plain
    assert "生成计划" in plain
    assert "不用先跑诊断" in plain

    # 无冒号：「### 步骤1 分析关键约束」+「可能角度」+「取舍」
    no_colon = """### 步骤1 分析关键约束
你贴的是④验证价值。
### 步骤2 可能角度
一是解释；二是推进。
### 步骤3 取舍
不能编字段。
### 结论
④有 POC/GP1–3，进度 0/4。贴文里没有 ICC 等宣称边界字样，不要说落在 GP1。
"""
    stripped = _strip_consultant_cot(no_colon)
    assert "步骤1" not in stripped
    assert "可能角度" not in stripped
    assert "取舍" not in stripped or "不要说落在" in stripped
    assert "0/4" in stripped
    assert "ICC" in stripped


def test_generate_answer_domain_evolution_scan_short_circuits(monkeypatch, tmp_path):
    """「扫描领域进化」须跳过 LLM，固定回执，不含 navigate FDE。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import asyncio

    from core.apps.digital_human.service import voice_pipeline

    called = {"llm": False}

    def _boom(*_a, **_k):
        called["llm"] = True
        raise AssertionError("must not call LLM for evolution scan command")

    monkeypatch.setattr(
        "core.apps.digital_human.service.domain_evolution_bridge.scan_domain_evolution_proposals",
        lambda **_k: {"created": ["x"], "skipped": [], "pending": 1},
    )
    # If short-circuit fails, agent path would be hit — poison common entry points.
    monkeypatch.setattr(
        voice_pipeline,
        "_ensure_consultant_llm",
        _boom,
        raising=False,
    )

    for cmd in ("扫描领域进化", "扫描领域进化。", "领域进化扫描"):
        answer, audio = asyncio.run(
            voice_pipeline.generate_answer(
                cmd,
                actor_id="tester",
                scopes=["evolution:decide"],
            )
        )
        assert called["llm"] is False
        assert "领域进化扫描完成" in answer
        assert "ACTION:navigate" not in answer
        assert "/diagnostics/fde" not in answer
        assert audio == b""


def test_soften_consultant_jargon_gate0_and_steps():
    from core.apps.digital_human.service.voice_pipeline import (
        _polish_consultant_answer,
        _soften_consultant_jargon,
    )

    raw = (
        "**结论：按八步走。** Gate0 进场决策手勾后，"
        "再走 ②评估域 → ③诊断 → ④试点 → ⑤部署 → ⑥金丝雀 → ⑦采纳 → ⑧运营监控。"
    )
    out = _soften_consultant_jargon(raw)
    assert "Gate0" not in out
    assert "gate0" not in out.lower()
    assert "手勾" not in out
    assert "进场" in out
    assert "②评估域 → ③诊断" not in out
    assert "问题重构" in out
    assert "验证价值" in out
    assert "平台离线包" in out
    assert "评测护栏" in out
    assert "验收移交" in out
    assert "③诊断" not in out
    assert "④试点" not in out
    polished = _polish_consultant_answer(
        "### 步骤1：分析\nx\n### 结论\nGate0 手勾即可，不必先诊断。"
    )
    assert "步骤1" not in polished
    assert "Gate0" not in polished
    assert "进场" in polished or "勾选" in polished


def test_scan_domain_evolution_utterance_skips_llm(monkeypatch, tmp_path):
    """打字「扫描领域进化。」须短路，不得走 LLM / navigate FDE。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.apps.digital_human.service.voice_pipeline as vp

    def boom(*_a, **_k):
        raise AssertionError("scan utterance must not call agent registry")

    monkeypatch.setattr(
        "core.apps.digital_human.service.domain_evolution_bridge.scan_domain_evolution_proposals",
        lambda **_k: {"created": ["p1"], "skipped": [], "pending": 1},
    )
    monkeypatch.setattr("core.harness.integration.get_agent_registry", boom)

    answer, audio = asyncio.run(
        vp.generate_answer(
            "扫描领域进化。",
            actor_id="tester",
            scopes=["evolution:decide"],
        )
    )
    assert "领域进化扫描完成" in answer
    assert "新建 1" in answer
    assert "进化运营" in answer
    assert "[ACTION:navigate:" not in answer
    assert audio == b""


_FDE_GUIDES_JSON = (
    '[{"id":"get_delivery_plan","hard":true,'
    '"when":["如何得到","如何通过","得到一个","得到以个","怎么得到"],'
    '"about":["交付计划","生成计划"],'
    '"exclude_when":["已经生成","已生成","正确吗","对不对","下一步","下面"],'
    '"answer_from":["生成计划怎么做"],'
    '"append":"进场确认是计划生成之后的锁定，你这句问的是出计划，生成即可。后续页签等你追问再讲。"},'
    '{"id":"after_delivery_plan","hard":true,'
    '"when":["正确吗","对不对"],'
    '"require_about":["交付计划","计划"],'
    '"require_any":["正确","对不对"],'
    '"answer_from":["交付计划下一步","进场确认怎么做"],'
    '"append":"计划对不对要对照本页阶段。我不能替你签发计划正确，请你在计划区核对。"},'
    '{"id":"page_next_step","intent":"next_step",'
    '"exclude_when":["删除","清除","如何得到","如何生成"],'
    '"answer_from":["交付计划下一步"],'
    '"append":"只按本页下一步实况指路，不要假定已生成计划。"}]'
)


def test_delivery_plan_howto_short_circuits_without_full_chain(monkeypatch):
    """问如何得到交付计划：直答，不捆进场、不背全页签、不走 LLM。"""
    import core.apps.digital_human.service.voice_pipeline as vp

    def boom(*_a, **_k):
        raise AssertionError("delivery-plan howto must not call agent registry")

    monkeypatch.setattr("core.harness.integration.get_agent_registry", boom)

    q = "我收到了客户的需求，我希望FDE能够完成这个需求，我如何通过管理画面得到一个交付计划以便于实施"
    page = (
        "已选客户: 是；客户名: MTW-syu；"
        f"页面答法包: {_FDE_GUIDES_JSON}；"
        "生成计划怎么做: 选客户→打开「交付计划」→粘贴或上传需求→点「生成计划」。不必先跑问题重构。；"
        "本页名词解释: 页签真名：业务认知 → 评估域 → 问题重构 → 验证价值 → 运营监控"
    )
    answer, audio = asyncio.run(vp.generate_answer(q, page_data=page))
    assert "MTW-syu" in answer
    assert "生成计划" in answer
    assert "进场确认是计划生成之后" in answer or "生成之后的锁定" in answer
    assert "四步" not in answer
    assert "评估域 → 问题重构" not in answer
    assert "江苏锁安" not in answer
    assert "[ACTION:navigate:" not in answer
    assert audio == b""


def test_asks_how_to_get_delivery_plan_excludes_already_generated():
    """已生成/计划对不对/下一步 不得命中出计划短路。"""
    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    page = (
        f"页面答法包: {_FDE_GUIDES_JSON}；"
        "生成计划怎么做: 选客户→点生成计划。；"
        "交付计划下一步: 已有计划请展开进场。"
    )
    howto_q = (
        "我收到了客户的需求，我希望FDE能够完成这个需求，"
        "我如何通过管理画面得到以个交付计划以便于实施"
    )
    howto = try_answer_from_page_guides(howto_q, page)
    assert howto and "生成计划" in howto
    follow = "我已经生成了交付计划，下面要怎么做？这个交付计划正确吗？"
    follow_ans = try_answer_from_page_guides(follow, page)
    assert follow_ans and "已有计划" in follow_ans
    assert "选客户→点生成计划" not in follow_ans
    assert try_answer_from_page_guides("交付计划对不对", page)
    out = try_answer_from_page_guides("计划出来了下一步怎么做", page)
    assert out and "已有计划" in out


def test_page_next_step_intent_binds_live_field_without_upload_keywords():
    """intent:next_step：已上传+下面怎么做 → 读*下一步实况，不靠上传关键词包。"""
    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    page = (
        f"页面答法包: {_FDE_GUIDES_JSON}；"
        "已上传需求文件: req.md；"
        "交付计划下一步: 点本页「生成计划」按钮（不需要先跑问题重构/诊断）；"
        "生成计划怎么做: 选客户→点生成计划。"
    )
    ans = try_answer_from_page_guides("我已经上传了文件，下面应该怎么做？", page)
    assert ans and "点本页「生成计划」" in ans
    assert "选客户→点生成计划" not in ans
    assert "只按本页" in ans or "不要假定" in ans


def test_page_next_step_intent_auto_picks_suffix_field():
    """intent:next_step 且未写 answer_from 时，自动取标签以「下一步」结尾的字段。"""
    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    guides = (
        '[{"id":"page_next_step","intent":"next_step",'
        '"exclude_when":["删除"],'
        '"append":"按实况。"}]'
    )
    page = f"页面答法包: {guides}；某页下一步: 先点保存。"
    ans = try_answer_from_page_guides("接下来下面应该怎么做", page)
    assert ans and "先点保存" in ans


def test_where_diagnosis_report_not_confused_with_phase_ops():
    """「怎么看诊断报告」须指本页报告卡片，不得命中阶段验收答法。"""
    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    guides = (
        '[{"id":"where_diagnosis_report","hard":true,'
        '"when":["怎么看","哪里看","在哪看"],'
        '"about":["诊断报告","诊断结果","现场诊断"],'
        '"require_any":["诊断报告","诊断结果","现场诊断"],'
        '"answer_from":["诊断报告在哪看"],'
        '"append":"勿指路到诊断与治理。"},'
        '{"id":"where_phases_acceptance","hard":true,'
        '"when":["怎么看","哪里看","在哪看"],'
        '"about":["阶段","交付物","验收","ICC","并发"],'
        '"require_any":["哪","怎么看","阶段","交付物","验收"],'
        '"exclude_when":["诊断报告","诊断结果","现场诊断"],'
        '"answer_from":["阶段交付物验收在哪看"],'
        '"append":"展开左侧各阶段看 ops。"}]'
    )
    page = (
        f"页面答法包: {guides}；"
        "诊断报告在哪看: ③提交诊断后同页下方「诊断报告」卡片点展开。；"
        "阶段交付物验收在哪看: 展开左侧各阶段看步骤与 ops。"
    )
    ans = try_answer_from_page_guides("怎么看诊断报告？", page)
    assert ans and "诊断报告」卡片" in ans
    assert "展开左侧各阶段" not in ans
    assert "诊断与治理" in ans  # append 纠偏出现即可
    # 阶段验收问句仍走旧答法
    phase = try_answer_from_page_guides("验收口径怎么看？", page)
    assert phase and "展开左侧各阶段" in phase


def test_where_to_go_survives_semicolon_inside_append():
    """append 含中文分号时仍能解析答法包，交接态推「去下一步→评估域」。"""
    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    guides = (
        '[{"id":"where_to_go","hard":true,'
        '"when":["去哪里","为好","去向"],'
        '"about":["去向","哪里","下一步","交付计划","说明书","问题重构","去下一步"],'
        '"require_any":["去哪","为好","去向","应该去"],'
        '"answer_from":["本屏首选去向"],'
        '"append":"有「本屏首选去向」只推那一条；打开交付计划只是回看。"}]'
    )
    page = (
        f"页面答法包: {guides}；"
        "本屏首选去向: 首选：点「去下一步」进入「评估域」。打开交付计划只是回看。；"
        "计划下一步阶段: 评估域"
    )
    q = (
        "这个画面有四个去向：打开交付计划、业务说明书、继续问题重构、去下一步。"
        "我到底应该去哪里为好？"
    )
    ans = try_answer_from_page_guides(q, page)
    assert ans and "去下一步" in ans and "评估域" in ans
    assert "只推那一条" in ans or "只念这一条" in ans
    assert "先核口径" not in ans and "核对诚实锁" not in (ans or "")
    # 不得因 answer_from 多字段把同一句首选念两遍以上
    assert ans.count("首选：点「去下一步」") == 1


def test_paths_add_node_hard_guide_uses_canvas_not_form_lines():
    """「增加一个节点」须走画布下一跳，禁止旧「每行手填」；howto 不复读两遍。"""
    import json

    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    howto = (
        "加节点：左侧选中已有路径→确认起点→点画布下带「下一跳：」前缀的芯片。"
        "「添加一条诊断路径」=新建整条，不是往链上加节点。"
    )
    guides = [
        {
            "id": "paths_add_node",
            "hard": True,
            "when": ["增加一个节点", "加一个节点", "节点", "下一跳"],
            "about": ["推理路径", "路径", "节点"],
            "require_any": ["加", "节点", "下一跳"],
            "answer_from": ["推理路径怎么改"],
            "append": "勿把「添加一条诊断路径」当成加节点；勿答成旧表单逐步填写。",
        }
    ]
    page = (
        "页面答法包: "
        + json.dumps(guides, ensure_ascii=False)
        + f"；推理路径怎么改: {howto}；"
    )
    ans = try_answer_from_page_guides("如何给推理路径里增加一个节点？", page) or ""
    assert "下一跳" in ans
    assert "旧表单" in ans or "添加一条诊断路径" in ans
    assert "匹配 TrainingProgram" not in ans
    # 不应「howto + 正解：howto」双段复读
    assert ans.count("点画布下带「下一跳：」") == 1


def test_compose_skips_duplicate_zhengjie_howto():
    """旧 append「正解：」+全文 howto 时，compose 应去重。"""
    import json

    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    howto = "加节点：点下一跳芯片。"
    guides = [
        {
            "id": "paths_add_node",
            "hard": True,
            "when": ["加节点", "节点"],
            "about": ["推理路径", "节点"],
            "require_any": ["加", "节点"],
            "answer_from": ["推理路径怎么改"],
            "append": f"正解：{howto} 勿再答成旧表单。",
        }
    ]
    page = "页面答法包: " + json.dumps(guides, ensure_ascii=False) + f"；推理路径怎么改: {howto}；"
    ans = try_answer_from_page_guides("推理路径加节点？", page) or ""
    assert ans.count("点下一跳芯片") == 1
    assert "正解：" not in ans


def test_paths_add_node_hard_skips_when_user_cannot_see_chip():
    """「没看到下一跳」不得 hard 复读背稿，应放行给地图+LLM。"""
    import json

    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    guides = [
        {
            "id": "paths_add_node",
            "hard": True,
            "when": ["加节点", "节点", "下一跳"],
            "about": ["推理路径", "节点"],
            "require_any": ["加", "节点", "下一跳"],
            "exclude_when": ["没看到", "看不到", "找不到", "没有"],
            "answer_from": ["推理路径怎么改"],
            "append": "芯片在画布上方。",
        }
    ]
    page = (
        "页面答法包: "
        + json.dumps(guides, ensure_ascii=False)
        + "；推理路径怎么改: 点下一跳；"
    )
    assert try_answer_from_page_guides("没看到「下一跳：」啊", page) is None
    assert try_answer_from_page_guides("推理路径怎么加节点？", page)


def test_screen_howto_does_not_short_circuit_soft_guides():
    """「这个画面怎么操作/看不懂」不得被软答法包定稿；hard 反模式仍可短路。"""
    from core.apps.digital_human.service.page_guides import (
        is_screen_howto_question,
        try_answer_from_page_guides,
    )

    soft = (
        '[{"id":"edit_reasoning_path",'
        '"when":["怎么操作","看不懂","怎么改"],'
        '"about":["推理路径","路径"],'
        '"require_any":["推理路径","路径"],'
        '"answer_from":["推理路径怎么改"],'
        '"append":"背稿三下操作。"}]'
    )
    hard = (
        '[{"id":"paths_anti_drag_generate","hard":true,'
        '"when":["点生成","生成保存","新建关系"],'
        '"about":["推理路径","路径"],'
        '"require_any":["生成","新建"],'
        '"answer_from":["推理路径怎么改"],'
        '"append":"硬纠偏：不能新建类关系；禁止点生成当保存。"}]'
    )
    page_soft = f"页面答法包: {soft}；推理路径怎么改: 画布下一跳保存。"
    page_hard = f"页面答法包: {hard}；推理路径怎么改: 画布下一跳保存。"
    q = "这个画面怎么操作？（推理路径）看不懂画面内容"
    assert is_screen_howto_question(q)
    assert try_answer_from_page_guides(q, page_soft) is None
    assert try_answer_from_page_guides("推理路径能不能点生成保存？", page_hard)
    assert "禁止点生成" in (
        try_answer_from_page_guides("推理路径能不能点生成保存？", page_hard) or ""
    )


def test_docgen_field_questions_do_not_hard_short_circuit():
    """字段类问题不再 hard 短路；交给 platform_consultant Skill 取证。"""
    import json

    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    # 生产答法包已去掉 docgen_what_fields；即使残留 soft guide 也不得 hard 念字段
    guides = [
        {
            "id": "docgen_what_fields",
            "hard": False,
            "when": ["要什么字段", "需要什么字段", "文档里需要什么", "实体资料"],
            "about": ["从文档生成", "知识图", "字段"],
            "answer_from": ["本域必填字段"],
        }
    ]
    page = (
        "页面答法包: "
        + json.dumps(guides, ensure_ascii=False)
        + "；本域必填字段: 求职者：seeker_id、name；"
    )
    assert try_answer_from_page_guides("文档里需要什么字段的数据？", page) is None


def test_ws_context_page_data_cap_keeps_consultant_guides():
    """WebSocket context 截断上限须高于答法包 JSON，否则 where_to_go 永不明中。"""
    import inspect

    from core.apps.digital_human.service import voice_pipeline as vp

    src = inspect.getsource(vp.voice_chat_handler)
    assert "[:8192]" in src or "8192]" in src
    assert "[:1400]" not in src
    pad = "页面答法包: " + ("x" * 1600) + "；本屏首选去向: 首选：点「去下一步」进入「评估域」。"
    assert len(pad) > 1400
    kept = pad[:8192]
    assert "本屏首选去向" in kept
    assert "去下一步" in kept


def test_delivery_plan_followup_does_not_repeat_howto(monkeypatch):
    """已生成后问下一步/对不对：直答下一步，不复读出计划教程。"""
    import core.apps.digital_human.service.voice_pipeline as vp

    def boom(*_a, **_k):
        raise AssertionError("followup must not call agent registry")

    monkeypatch.setattr("core.harness.integration.get_agent_registry", boom)
    q = "我已经生成了交付计划，下面要怎么做？这个交付计划正确吗？"
    page = (
        "已选客户: 是；客户名: MTW-syu；"
        f"页面答法包: {_FDE_GUIDES_JSON}；"
        "已有交付计划: 是；"
        "交付计划下一步: 已有计划请展开进场或刷新进度。；"
        "进场确认怎么做: 谈定后在本页勾选进场。；"
        "生成计划怎么做: 选客户→点「生成计划」。"
    )
    answer, audio = asyncio.run(vp.generate_answer(q, page_data=page))
    assert "MTW-syu" in answer
    assert "已有计划" in answer
    assert "如何得到交付计划：选客户" not in answer
    assert "域名显示名不是客户" not in answer
    assert "签发" in answer or "核对" in answer
    assert audio == b""


_EVO_GUIDES_JSON = (
    '[{"id":"how_is_evolution","hard":true,'
    '"when":["怎么样","现状"],'
    '"about":["进化","待批"],'
    '"require_any":["怎么样","现状","状态"],'
    '"exclude_when":["扫描领域","批准第"],'
    '"answer_from":["待批提案数","已应用提案数","宣称E5","改生产选模"],'
    '"append":"以上是本页此刻数字。不宣称已达 E5，也没有改生产选模。"}]'
)


def test_evolution_page_guides_beat_status_query_without_login(monkeypatch):
    """本页 Layer A 优先于 evo.status_query；无 JWT 仍答画面数字。"""
    import core.apps.digital_human.service.voice_pipeline as vp

    def boom(*_a, **_k):
        raise AssertionError("evolution how-is must not call agent")

    monkeypatch.setattr("core.harness.integration.get_agent_registry", boom)
    page = (
        f"页面答法包: {_EVO_GUIDES_JSON}；"
        "待批提案数: 3；已应用提案数: 1；宣称E5: 否；改生产选模: 否"
    )
    answer, audio = asyncio.run(vp.generate_answer("进化得怎么样", page_data=page, actor_id=""))
    assert "未登录" not in answer
    assert "3" in answer
    assert "本页此刻数字" in answer
    assert audio == b""


def test_evolution_guides_do_not_steal_scan_command(monkeypatch, tmp_path):
    """答法包在场时，扫描领域进化仍走 dispatch。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    import core.apps.digital_human.service.voice_pipeline as vp

    monkeypatch.setattr(
        "core.apps.digital_human.service.domain_evolution_bridge.scan_domain_evolution_proposals",
        lambda **_k: {"created": ["p1"], "skipped": [], "pending": 1},
    )
    page = f"页面答法包: {_EVO_GUIDES_JSON}；待批提案数: 3"
    answer, _ = asyncio.run(
        vp.generate_answer(
            "扫描领域进化。",
            page_data=page,
            actor_id="tester",
            scopes=["evolution:decide"],
        )
    )
    assert "领域进化扫描完成" in answer


def test_soften_consultant_jargon_cross_domain_codes():
    """全场景：进化/字段代号也要白话化，不限 FDE。"""
    from core.apps.digital_human.service.voice_pipeline import _soften_consultant_jargon

    out = _soften_consultant_jargon(
        "当前 HUMAN_GATE 2 条；purpose_bind 仅写回执；hasCustomer 为 true；"
        "e5_claimed 恒 false；seed_qa 草稿。"
    )
    assert "HUMAN_GATE" not in out
    assert "purpose_bind" not in out
    assert "hasCustomer" not in out
    assert "e5_claimed" not in out
    assert "seed_qa" not in out
    assert "待你确认" in out
    assert "顾问绑定回执" in out or "回执" in out
    assert "已选客户" in out
    assert "标准答法" in out


def test_ensure_consultant_llm_resolves_auto(monkeypatch):
    from types import SimpleNamespace
    from core.apps.digital_human.service import voice_pipeline

    bound = {}

    class DummyAdapter:
        pass

    def fake_ensure(agent, *, model_name, force=False):
        bound["model_name"] = model_name
        agent._model = DummyAdapter()
        return agent._model

    monkeypatch.setattr(
        "core.harness.utils.model_injection.ensure_agent_model", fake_ensure
    )
    monkeypatch.setattr(
        "core.harness.utils.model_injection.best_model_for_purpose_with_meta",
        lambda p, messages=None: {
            "model": "qwen2.5:3b",
            "model_purpose": "agent" if p == "auto" else "wrong",
        },
    )

    agent = SimpleNamespace(
        _model=None,
        _config=SimpleNamespace(model="hardcoded:99b", metadata={"system_prompt": "你是小朱"}),
        _conv_config=SimpleNamespace(system_prompt="default"),
    )
    voice_pipeline._ensure_consultant_llm(agent, "怎么在平台上建 Agent")
    assert bound["model_name"] == "qwen2.5:3b"
    assert isinstance(agent._model, DummyAdapter)
    assert agent._conv_config.system_prompt == "你是小朱"


def test_ensure_consultant_llm_rebinds_existing_remote(monkeypatch):
    from types import SimpleNamespace
    from core.apps.digital_human.service import voice_pipeline

    bound = {}

    class DummyAdapter:
        def __init__(self, name):
            self.model_name = name

    def fake_ensure(agent, *, model_name, force=False):
        bound["model_name"] = model_name
        bound["force"] = force
        agent._model = DummyAdapter(model_name)
        return agent._model

    monkeypatch.setattr("core.harness.utils.model_injection.ensure_agent_model", fake_ensure)
    monkeypatch.setattr(
        "core.harness.utils.model_injection.best_model_for_purpose_with_meta",
        lambda p, messages=None: {"model": "qwen2.5:3b", "model_purpose": "chat"},
    )

    agent = SimpleNamespace(
        _model=DummyAdapter("deepseek-chat"),
        _config=SimpleNamespace(model="auto", metadata={}),
        _conv_config=SimpleNamespace(system_prompt=""),
    )
    voice_pipeline._ensure_consultant_llm(agent, "你好")
    assert bound["model_name"] == "qwen2.5:3b"
    assert bound["force"] is True
    assert agent._model.model_name == "qwen2.5:3b"


def test_generate_answer_echo_fallback_only_when_no_agent(monkeypatch):
    """确认 echo fallback 仍存在作为最后防线（双保险，非主路径）。"""
    from core.apps.digital_human.service import voice_pipeline
    src = open(voice_pipeline.__file__).read()
    assert '收到:' in src  # fallback 保留


# ═══════════════════════════════════════════════════════════
# P1-2: 轨迹 → ShareGPT 数据集闭环
# ═══════════════════════════════════════════════════════════

def test_export_sharegpt_dataset(monkeypatch, tmp_path):
    """数字人轨迹聚合为训练侧 ShareGPT JSONL（与 auto_trigger 格式一致）。"""
    import json as _json
    from pathlib import Path as _Path
    from core.apps.digital_human.service import trajectory_collector as _tc
    traj_dir = tmp_path / "trajectories"
    traj_dir.mkdir()
    _tc._TRAJ_DIR = _Path(str(traj_dir))  # 模块级常量直接指向 tmp（env 已被模块缓存）

    from core.apps.digital_human.service.trajectory_collector import collect_turn, export_sharegpt_dataset
    collect_turn("sess_a", "user", "你好")
    collect_turn("sess_a", "assistant", "你好！有什么可以帮你？")
    collect_turn("sess_b", "user", "单轮噪音")

    out_dir = tmp_path / "training"
    r = export_sharegpt_dataset(output_dir=str(out_dir), min_turns=2)
    assert r["samples"] == 1
    assert r["skipped_sessions"] == ["sess_b"]
    data = _json.loads(open(r["output_path"]).read())
    assert data["conversations"] == [
        {"from": "human", "value": "你好"},
        {"from": "gpt", "value": "你好！有什么可以帮你？"},
    ]
    # 与 auto_trigger._convert_to_sharegpt 的输出结构一致（from/value 字段名）
    assert data["conversations"][0]["from"] == "human"


def test_export_sharegpt_empty(monkeypatch, tmp_path):
    from pathlib import Path as _Path
    from core.apps.digital_human.service import trajectory_collector as _tc
    traj_dir = tmp_path / "trajectories"
    traj_dir.mkdir()
    _tc._TRAJ_DIR = _Path(str(traj_dir))
    from core.apps.digital_human.service.trajectory_collector import export_sharegpt_dataset
    r = export_sharegpt_dataset(output_dir=str(tmp_path / "training"))
    assert r["samples"] == 0


# ═══════════════════════════════════════════════════════════
# P1-3: ASR 容器格式嗅探
# ═══════════════════════════════════════════════════════════

def test_transcribe_detects_webm_suffix(monkeypatch, tmp_path):
    """webm 魔数 → 临时文件用 .webm 后缀（不再误导为 .wav）。"""
    captured = {}

    class FakeWhisper:
        def transcribe(self, path):
            captured["suffix"] = path.split(".")[-1]
            return [{"text": "你好"}]

    async def fake_get_whisper():
        return FakeWhisper()

    monkeypatch.setattr("core.apps.digital_human.service.voice_pipeline._get_whisper", fake_get_whisper)
    # webm EBML 魔数
    text = asyncio.run(transcribe(b"\x1a\x45\xdf\xa3fake-webm"))
    assert text == "你好"
    assert captured["suffix"] == "webm"


# ═══════════════════════════════════════════════════════════
# P2-4: 页面实时数据注入链路
# ═══════════════════════════════════════════════════════════

def test_generate_answer_injects_page_data(monkeypatch):
    """page_data 参数注入 run_ctx，最终进入 AgentContext.variables._run_context。"""
    from core.apps.digital_human.service import voice_pipeline

    captured = {}

    class FakeAgent:
        async def execute(self, ctx):
            captured["run_ctx"] = (ctx.variables or {}).get("_run_context", {})
            from core.harness.interfaces import AgentResult
            return AgentResult(success=True, output={"answer": "根据页面数据回答"})

    class FakeRegistry:
        def get(self, name):
            if name == "materials_chat":
                return FakeAgent()
            return None

    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(
        "core.apps.digital_human.service.platform_status_brief.build_platform_status_brief",
        lambda **kw: "brief",
    )

    async def run():
        return await voice_pipeline.generate_answer(
            "当前系统健康吗",
            page_context={"route": "/diagnostics", "label": "诊断概览"},
            session_id="dh_test",
            page_data="layerStatus: infra=healthy, core=degraded; unhealthyLayers: core",
        )

    answer, _ = asyncio.run(run())
    assert answer == "根据页面数据回答"
    assert captured["run_ctx"]["page_data"] == "layerStatus: infra=healthy, core=degraded; unhealthyLayers: core"
    assert captured["run_ctx"]["current_page_label"] == "诊断概览"


def test_page_data_empty_does_not_inject(monkeypatch):
    """无 page_data 时不注入该字段（保持既有行为）。"""
    from core.apps.digital_human.service import voice_pipeline

    captured = {}

    class FakeAgent:
        async def execute(self, ctx):
            captured["run_ctx"] = (ctx.variables or {}).get("_run_context", {})
            from core.harness.interfaces import AgentResult
            return AgentResult(success=True, output={"answer": "ok"})

    class FakeRegistry:
        def get(self, name):
            if name == "materials_chat":
                return FakeAgent()
            return None

    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(
        "core.apps.digital_human.service.platform_status_brief.build_platform_status_brief",
        lambda **kw: "brief",
    )

    async def run():
        return await voice_pipeline.generate_answer("你好")

    asyncio.run(run())
    assert "page_data" not in captured["run_ctx"]


def test_consultant_status_frame_uses_infra_auto_select(monkeypatch):
    from core.apps.digital_human.service import voice_pipeline

    monkeypatch.setattr(
        "core.harness.utils.model_injection.best_model_for_purpose_with_meta",
        lambda p, messages=None: {"model": "picked-by-infra", "model_purpose": "agent"},
    )
    frame = voice_pipeline._consultant_status_frame("怎么在平台上建 Agent")
    assert frame["type"] == "status"
    assert frame["data"] == "thinking"
    assert frame["model"] == "picked-by-infra"
    assert frame["purpose"] == "agent"
    screen = voice_pipeline._consultant_status_frame("这个画面的功能是什么")
    assert screen["model"] == "picked-by-infra"


def test_role_ack_detects_polite_variant():
    from core.apps.digital_human.service.voice_pipeline import _is_consultant_role_ack

    assert _is_consultant_role_ack(
        "好的，了解了您的角色和要求。我会严格按照您的指示进行回答。请告诉我，您是想做一个应用还是做一个Agent呢？"
    )


def test_generate_answer_does_not_template_audit_or_factory(monkeypatch):
    """Audit / Agent-vs-工厂 questions go through the consultant with injected facts."""
    from core.apps.digital_human.service import voice_pipeline
    from core.harness.interfaces import AgentResult

    captured = {}

    # 为何：出答强制核对 howto 会挡过短 stub；假答复须 ≥8 字且像可执行说明
    stub = "LLM_RAN：先看本页审核卡片再改。"

    class FakeConsultant:
        async def execute(self, ctx):
            captured["msg"] = ctx.variables.get("message", "")
            return AgentResult(success=True, output={"answer": stub})

    class FakeRegistry:
        def get(self, name):
            return FakeConsultant() if name == "platform_consultant" else None

    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(voice_pipeline, "_ensure_consultant_llm", lambda *_a, **_k: "m")
    monkeypatch.setattr(voice_pipeline, "_consultant_model_meta", lambda _t="": {"model": "m", "model_purpose": "reasoning"})

    q = "解读一下这个画面的审核结果并告知我应该怎么做"
    data = "skillId: upload_video；issue0: error/unrealized_side_effect SIDE_EFFECT_UNREALIZED"
    ctx = {"route": "/workspace/skills", "label": "Skill", "purpose": "工作区 Skill"}
    answer, _ = asyncio.run(voice_pipeline.generate_answer(q, page_context=ctx, page_data=data))
    assert answer == stub
    assert "upload_video" in captured["msg"]
    assert "unrealized_side_effect" in captured["msg"]
    assert q in captured["msg"]

    q2 = "我想做一个分析视频的应用，应该是做一个agent还是通过应用工厂做一个应用？"
    answer2, _ = asyncio.run(voice_pipeline.generate_answer(q2))
    # Consultant answer may append factory handoff CTA after LLM output
    assert answer2.startswith("LLM_RAN")
    assert "/app/factory" in answer2 or "应用工厂" in answer2 or "/app/factory" in captured["msg"] or "应用工厂" in captured["msg"]


def test_generate_answer_injects_this_session_dialogue(monkeypatch, tmp_path):
    from core.apps.digital_human.service import trajectory_collector as traj
    from core.apps.digital_human.service import voice_pipeline
    from core.harness.interfaces import AgentResult

    traj._TRAJ_DIR = tmp_path
    captured = {}

    class FakeConsultant:
        async def execute(self, ctx):
            captured["msg"] = ctx.variables.get("message", "")
            return AgentResult(success=True, output={"answer": "LLM_RAN"})

    class FakeRegistry:
        def get(self, name):
            return FakeConsultant() if name == "platform_consultant" else None

    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(voice_pipeline, "_ensure_consultant_llm", lambda *_a, **_k: "m")
    sid = "dh_continuity_test"
    traj.collect_turn(sid, "user", "解读一下这个画面的审核结果并告知我应该怎么做")
    traj.collect_turn(sid, "assistant", "upload_video 说会真上传但没绑 Tool")
    asyncio.run(
        voice_pipeline.generate_answer(
            "能不能把解读精简一点解释？",
            session_id=sid,
            page_data="skillId: upload_video；issue0: error/unrealized_side_effect",
        )
    )
    assert "本会话刚才" in captured["msg"]
    assert "解读一下这个画面的审核结果" in captured["msg"]
    assert captured["msg"].index("能不能把解读精简一点解释？") < captured["msg"].index("本会话刚才")


def test_recent_session_turns_reads_jsonl(tmp_path):
    from core.apps.digital_human.service import trajectory_collector as traj

    traj._TRAJ_DIR = tmp_path
    traj.collect_turn("s1", "user", "第一问审核")
    traj.collect_turn("s1", "assistant", "去绑 Tool")
    turns = traj.recent_session_turns("s1", max_turns=4)
    assert [t["role"] for t in turns] == ["user", "assistant"]
    text = traj.format_session_dialogue(turns)
    assert "本会话刚才" in text
    assert "第一问审核" in text


def test_role_ack_falls_back_to_page_facts(monkeypatch):
    from core.apps.digital_human.service import voice_pipeline
    from core.harness.interfaces import AgentResult

    class FakeConsultant:
        async def execute(self, ctx):
            return AgentResult(
                success=True,
                output={"answer": "了解了您的角色。请告诉我用户的具体需求。"},
            )

    class FakeRegistry:
        def get(self, name):
            return FakeConsultant() if name == "platform_consultant" else None

    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(voice_pipeline, "_ensure_consultant_llm", lambda *_a, **_k: "m")
    data = "skillId: upload_video；issue0: error/unrealized_side_effect SIDE_EFFECT_UNREALIZED"
    answer, _ = asyncio.run(
        voice_pipeline.generate_answer(
            "根据这个画面的审核结果，我应该怎么做？",
            page_data=data,
        )
    )
    assert "upload_video" in answer
    assert "了解了您的角色" not in answer
    assert "SIDE_EFFECT_UNREALIZED" not in answer
    assert "registe" not in answer


def test_unasked_factory_dump_falls_back_to_compact_audit(monkeypatch):
    from core.apps.digital_human.service import voice_pipeline
    from core.harness.interfaces import AgentResult

    dump = """好的，我会根据您提供的信息和平台实况简报中的信息来回答您的问题。

### 关于“解读一下这个画面的审核结果”

#### 做应用 vs 做 Agent
- **应用**：应用工厂
- **Agent**：对话角色
"""

    class FakeConsultant:
        async def execute(self, ctx):
            return AgentResult(success=True, output={"answer": dump})

    class FakeRegistry:
        def get(self, name):
            return FakeConsultant() if name == "platform_consultant" else None

    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(voice_pipeline, "_ensure_consultant_llm", lambda *_a, **_k: "m")
    data = "skillId: upload_video；auditSummary: 1错误 2警告；issue0: error/unrealized_side_effect 真上传：去安装 Tool"
    answer, _ = asyncio.run(
        voice_pipeline.generate_answer(
            "能不能把解读精简一点解释？",
            page_data=data,
        )
    )
    assert "upload_video" in answer
    assert "做应用 vs 做 Agent" not in answer
    assert "prompt" in answer or "改成只出文案" in answer


def test_general_question_keeps_inventory_and_llm_answer(monkeypatch):
    from core.apps.digital_human.service import voice_pipeline
    from core.harness.interfaces import AgentResult

    captured = {}

    class FakeConsultant:
        async def execute(self, ctx):
            captured["msg"] = ctx.variables.get("message", "")
            return AgentResult(
                success=True,
                output={
                    "answer": "【通用说明，非 aiPlat 既有】对象存储是把文件放到云上用 URL 访问。",
                },
            )

    class FakeRegistry:
        def get(self, name):
            return FakeConsultant() if name == "platform_consultant" else None

    calls = {}

    def fake_brief(**kw):
        calls["include_inventory"] = kw.get("include_inventory")
        return "=== 平台实况简报 ===\n工作区 Agent (1): factory_agent"

    monkeypatch.setenv("AIPLAT_DIGITAL_HUMAN_TTS", "false")
    monkeypatch.setattr("core.harness.integration.get_agent_registry", lambda: FakeRegistry())
    monkeypatch.setattr(voice_pipeline, "_ensure_consultant_llm", lambda *_a, **_k: "m")
    monkeypatch.setattr(
        "core.apps.digital_human.service.platform_status_brief.build_platform_status_brief",
        fake_brief,
    )
    data = "skillId: upload_video；issue0: error/unrealized_side_effect"
    answer, _ = asyncio.run(
        voice_pipeline.generate_answer("对象存储是什么？", page_data=data)
    )
    assert calls.get("include_inventory") is True
    assert "通用说明，非 aiPlat 既有" in answer
    assert "对象存储" in answer
    assert "改成只出文案" not in answer
