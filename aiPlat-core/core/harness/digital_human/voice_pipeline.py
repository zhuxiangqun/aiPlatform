"""

Voice Pipeline — ASR → Agent → TTS orchestration.



Reuses existing infra:

  - Whisper via InfraAudioAdapter (already wired in transcriber.py)

  - MaterialsChatAgent (already wired with RAG + 本体 + 记忆)

  - sys_tts_generate (new syscall, Edge TTS backend)

"""

from __future__ import annotations



import asyncio

import json

import logging

import os

import re

import io

from typing import AsyncIterator, Dict, List, Optional, Tuple
from core.harness.knowledge.domain_router import DomainRouter



logger = logging.getLogger("aiplat.digital_human")
_LAST_CONSULTANT_MODEL = ""
_LAST_CONSULTANT_PURPOSE = ""


def _agent_timeout_sec() -> float:
    """LLM+RAG budget for digital-human turns (env-overridable)."""
    try:
        return max(15.0, float(os.getenv("AIPLAT_DIGITAL_HUMAN_TIMEOUT_SEC", "90")))
    except Exception:
        return 90.0


_NO_MODEL_USER_MSG = (
    "当前没有可用的对话模型。请先在「模型管理」启用至少一个聊天模型，再回来问我。"
)

_CONSULTANT_COT_HEAD = re.compile(
    r"(?m)^(?:#{1,6}\s*)?(?:步骤\s*\d+\s*[:：].*(?:分析|约束|解读|方案|比较|结论|取舍)|"
    r"可能的(?:解读|回答)角度|方案比较|比较取舍)"
)
_CONSULTANT_CONCLUSION = re.compile(
    r"(?m)^(?:#{1,6}\s*)?(?:\*{0,2})?(?:步骤\s*\d+\s*[:：]\s*)?结论(?:\*{0,2})?\s*[:：]?\s*$"
)


def _strip_consultant_cot(text: str) -> str:
    """Drop ReAct 步骤1–4 / 方案比较 so the user only sees the final reply."""
    raw = (text or "").strip()
    if not raw:
        return raw
    head = raw[:2500]
    has_cot = bool(
        _CONSULTANT_COT_HEAD.search(head)
        or "可能的回答角度" in head
        or "比较取舍" in head
        or "分析问题关键约束" in head
    )
    if not has_cot:
        return raw
    # 常见：### 结论 / ### 步骤4：结论 —— 只留结论后正文（短答也保留）
    m = _CONSULTANT_CONCLUSION.search(raw)
    if m:
        rest = raw[m.end() :].lstrip(" \t\n-*")
        if len(rest) >= 8:
            return rest.strip()
    parts = re.split(r"\n-{3,}\s*\n", raw)
    if len(parts) >= 2 and (
        _CONSULTANT_COT_HEAD.search(parts[0]) or "步骤1" in parts[0][:200]
    ):
        cand = parts[-1].strip()
        if len(cand) >= 8:
            return cand
    # 兜底：丢掉以「步骤N」开头的整段，保留最后一块非步骤正文
    blocks = re.split(r"(?m)(?=^#{1,6}\s*步骤\s*\d+)", raw)
    if len(blocks) >= 2:
        tail = blocks[-1]
        # 若最后一块仍是步骤头，再剥一层标题
        tail = re.sub(
            r"(?m)^#{1,6}\s*步骤\s*\d+\s*[:：].*\n?",
            "",
            tail,
            count=1,
        ).strip()
        # 最后一块可能是「### 结论\n正文」
        m2 = _CONSULTANT_CONCLUSION.search(tail)
        if m2:
            after = tail[m2.end() :].lstrip(" \t\n-*")
            if len(after) >= 8:
                return after.strip()
        if len(tail) >= 8 and not _CONSULTANT_COT_HEAD.search(tail[:120]):
            return tail
    return raw


# 用户可见答复里的内部代号 → 白话（全场景；有序：先长串后短串）
_CONSULTANT_JARGON_SUBS: List[tuple[re.Pattern[str], str]] = [
    # —— FDE ——
    (re.compile(r"Gate\s*0\s*进场决策手勾|进场决策手勾"), "在页面上勾选「进场」确认"),
    (re.compile(r"Gate\s*0\s*(?:决策锁定|进场决策)?", re.I), "进场确认"),
    (re.compile(r"\bgate0\b", re.I), "进场确认"),
    (re.compile(r"按八步(?:走|推进|执行)?"), "按工作台上的步骤往下做"),
    (re.compile(r"FDE\s*八步"), "FDE 工作台步骤"),
    (re.compile(r"[①②③④⑤⑥⑦⑧](?:\s*[–—\-→～~]\s*[①②③④⑤⑥⑦⑧]){2,}"), "后续步骤"),
    # 旧内部简称链 → 画面页签真名（SSOT=前端 fdeSteps）
    (
        re.compile(
            r"②\s*评估域\s*[→\-–—]\s*③\s*诊断\s*[→\-–—]\s*④\s*试点\s*[→\-–—]\s*⑤\s*部署"
            r"\s*[→\-–—]\s*⑥\s*金丝雀\s*[→\-–—]\s*⑦\s*采纳\s*[→\-–—]\s*⑧\s*运营监控"
        ),
        "评估域 → 问题重构 → 验证价值 → 平台离线包 → 评测护栏 → 验收移交 → 运营监控",
    ),
    (re.compile(r"③\s*诊断"), "③ 问题重构"),
    (re.compile(r"④\s*试点"), "④ 验证价值"),
    (re.compile(r"⑤\s*部署"), "⑤ 平台离线包"),
    (re.compile(r"⑥\s*金丝雀"), "⑥ 评测护栏"),
    (re.compile(r"⑦\s*采纳"), "⑦ 验收移交"),
    # —— 进化 / 顾问台账 ——
    (re.compile(r"\bHUMAN_GATE\b"), "待你确认"),
    (re.compile(r"\bHUMAN_REJECTED\b"), "已拒绝"),
    (re.compile(r"\bAPPLIED\b"), "已生效"),
    (re.compile(r"\bAPPROVED\b"), "已批准"),
    (re.compile(r"\bROLLED_BACK\b"), "已回滚"),
    (re.compile(r"purpose_bind"), "顾问绑定回执"),
    (re.compile(r"seed_qa"), "金标纠偏"),
    (re.compile(r"sft_promote"), "微调晋升"),
    (re.compile(r"e5_claimed"), "完全自演进宣称"),
    (re.compile(r"production_model_changed"), "生产选模变更"),
    (re.compile(r"best_model_for_purpose"), "系统选模"),
    (re.compile(r"page_only(?:_brief)?"), "本页模式"),
    # —— 常见页面字段（模型偶尔原样念出）——
    (re.compile(r"\bhasCustomer\b"), "已选客户"),
    (re.compile(r"\bactiveTab\b"), "当前页签"),
    (re.compile(r"\bdeliveryPlanNeedsDiagnosis\b"), "生成计划是否要先诊断"),
    (re.compile(r"\bdeliveryPlanHowTo\b"), "生成计划怎么做"),
    (re.compile(r"\bguideGlossary\b"), "本页名词解释"),
    (re.compile(r"\bhasDiagnosis\b"), "已跑问题重构"),
    (re.compile(r"\bhasPoc\b"), "已跑验证价值"),
    (re.compile(r"\bhasDeploy\b"), "已有平台离线包"),
    (re.compile(r"\bcanaryPassed\b"), "评测护栏通过"),
    (re.compile(r"\badopted\b"), "已验收移交"),
    (re.compile(r"\bhasDomain\b"), "已评估域"),
    (re.compile(r"(?<![\u4e00-\u9fff])手勾(?![\u4e00-\u9fff])"), "手动勾选"),
    (re.compile(r"\*\*结论[:：]\s*"), "**"),
    (re.compile(r"(?m)^结论[:：]\s*"), ""),
]


def _soften_consultant_jargon(text: str) -> str:
    """把用户可见答复里的内部代号换成白话（全场景，不限 FDE）。

    Args:
        text: 已剥 CoT 的答复。
    """
    out = (text or "").strip()
    if not out:
        return out
    for pat, repl in _CONSULTANT_JARGON_SUBS:
        out = pat.sub(repl, out)
    return out.strip()


def _polish_consultant_answer(text: str) -> str:
    """顾问答复后处理：剥推理链 + 白话化内部代号。

    Args:
        text: 模型原始答复。
    """
    return _soften_consultant_jargon(
        _strip_consultant_cot(_rewrite_empty_model_answer(text))
    )


def _rewrite_empty_model_answer(text: str) -> str:
    raw = (text or "").strip()
    if raw in ("No model available", "No model available for sys_llm_generate"):
        return _NO_MODEL_USER_MSG
    if "No model available" in raw and len(raw) < 80:
        return _NO_MODEL_USER_MSG
    return text


_ROLE_ACK = (
    "了解了你的角色",
    "了解了您的角色",
    "了解你的角色",
    "了解您的角色",
    "我会严格按照",
    "请告诉我用户的具体需求",
    "请提供用户的问题",
    "等待用户提问",
    "请把用户的问题发给我",
    "想做一个应用还是做一个",
    "做一个应用还是做一个agent",
    "做一个应用还是做一个 Agent",
    "请提供详细信息，我会根据平台实况",
    "根据您提供的信息和平台实况简报",
)


def _is_consultant_role_ack(text: str) -> bool:
    """True when the model answered the instruction block instead of the user."""
    raw = (text or "").strip()
    if not raw:
        return False
    return any(m in raw for m in _ROLE_ACK)


def _asks_app_vs_agent(question: str) -> bool:
    from core.harness.digital_human.platform_status_brief import asks_app_vs_agent

    return asks_app_vs_agent(question)


def _is_unasked_app_vs_agent_dump(answer: str, question: str) -> bool:
    if _asks_app_vs_agent(question):
        return False
    raw = (answer or "").strip()
    if not raw:
        return False
    markers = (
        "做应用 vs 做 Agent",
        "做应用 vs 做Agent",
        "#### 如何选择",
        "应用走 /app/factory",
        "请提供详细信息，我会根据平台实况",
    )
    if any(m in raw for m in markers):
        return True
    return False


def _consultant_user_payload(
    question: str,
    brief: str,
    dialogue: str = "",
    about: str = "",
    constitution: str = "",
    knowledge: str = "",
    scope_note: str = "",
) -> str:
    """Assemble payload with preference chain then fact chain (物理分区).

    偏好链：本会话刚才（指代）+ 关于你（笔记）。
    事实链：心智卡 + 按需摘录 + 平台实况/当前页。
    会话轨迹不复制平台事实断言；需事实时以本轮 brief 为准。

    Args:
        question: current user utterance.
        brief: platform / page brief.
        dialogue: recent session turns (preference/deixis only).
        about: personal notes.
        constitution: mind card.
        knowledge: on-demand CAPABILITIES / wiki pack.
        scope_note: optional mixed-intent / page_only scope hint.
    """
    q = (question or "").strip()
    d = (dialogue or "").strip()
    a = (about or "").strip()
    c = (constitution or "").strip()
    k = (knowledge or "").strip()
    b = (brief or "").strip()
    n = (scope_note or "").strip()
    parts = [q]
    if n:
        parts.extend(["", "---", n])
    # Preference chain (how to help / deixis) — not platform inventory truth.
    pref: List[str] = []
    if d:
        pref.append(d)
    if a:
        pref.append(a)
    if pref:
        parts.extend(["", "=== 偏好链（称呼/风格/本会话指代；非平台事实源）==="])
        parts.extend(pref)
    # Fact chain (what is true / how to operate on platform).
    fact: List[str] = []
    if c:
        fact.append(c)
    if k:
        fact.append(k)
    if b:
        fact.append(b)
    if fact:
        parts.extend(["", "=== 事实链（画面/简报/心智卡；与偏好冲突时以本链为准）==="])
        parts.extend(fact)
    return "\n".join(parts).strip()


def _asks_how_to_get_delivery_plan(text: str) -> bool:
    """用户是否在问「如何得到/生成交付计划」（非整条实施路径）。

    「已经生成了…下面怎么做 / 计划对不对」不算，避免短路复读出计划教程。

    Args:
        text: 用户问句。
    """
    t = (text or "").strip()
    if not t:
        return False
    # 已出计划：后续怎么做 / 对不对 → 另走 follow-up，不复读出计划口令
    if _asks_delivery_plan_followup(t):
        return False
    about_plan = any(k in t for k in ("交付计划", "实施计划", "生成计划"))
    if not about_plan:
        return False
    # 必须是「如何得到/生成」类，不能单凭「怎么/生成」误伤「生成了以后怎么做」
    return any(
        h in t
        for h in (
            "如何得到",
            "如何生成",
            "怎么得到",
            "怎样得到",
            "如何出",
            "怎么出",
            "如何通过",
            "怎样通过",
            "得到一个",
            "得到一份",
            "得到以个",
            "出一个",
            "出一份",
        )
    )


def _asks_delivery_plan_followup(text: str) -> bool:
    """已有/刚生成交付计划后：问下一步或计划对不对。

    Args:
        text: 用户问句。
    """
    t = (text or "").strip()
    if not t:
        return False
    if not any(k in t for k in ("交付计划", "实施计划", "计划")):
        return False
    done = any(
        k in t
        for k in (
            "已经生成",
            "已生成",
            "生成了交付",
            "生成了计划",
            "已经有计划",
            "已有计划",
            "计划出来",
        )
    )
    ask_next = any(k in t for k in ("下面", "下一步", "然后", "接着", "怎么做", "如何做"))
    ask_ok = any(
        k in t
        for k in ("正确吗", "对不对", "合不合理", "靠谱吗", "计划正确", "这个交付计划正确")
    )
    return bool(done and (ask_next or ask_ok)) or bool(ask_ok and "交付计划" in t)


def _answer_delivery_plan_followup(page_data: str = "", question: str = "") -> str:
    """已生成计划后的下一步 / 正确性边界——用页面实况，不复读出计划教程。

    Args:
        page_data: 前端上报的 pageData 文本。
        question: 用户问句（用于是否追问正确性）。
    """
    from core.harness.digital_human.platform_status_brief import _parse_page_data_fields

    fields = _parse_page_data_fields(page_data or "")
    name = _field_any(fields, "客户名", "customerName", "customername")
    next_step = _field_any(
        fields, "交付计划下一步", "deliveryPlanNextStep", "deliveryplannextstep"
    )
    gate0 = _field_any(
        fields, "进场确认怎么做", "deliveryPlanGate0HowTo", "deliveryplangate0howto"
    )
    has_plan = _field_any(
        fields, "已有交付计划", "deliveryPlanHasExisting", "deliveryplanhasexisting"
    )
    lines: List[str] = []
    if name:
        lines.append(f"当前客户「{name}」。")
    if has_plan in ("是", "true", "True", "1") or "已有计划" in (next_step or ""):
        lines.append("交付计划已经在本页了。")
    elif has_plan in ("否", "false", "False", "0"):
        lines.append("画面上还没有已生成计划；若你刚点过生成，先刷新本页或看计划区是否已出阶段。")
    if next_step:
        lines.append(f"下一步：{next_step}")
    else:
        lines.append(
            "下一步：在计划页勾选「进场」确认（谈定部署方式/一期范围后再勾）；"
            "没勾不要承诺上线验收。后续页签你追问再展开。"
        )
    if gate0:
        lines.append("进场确认要你亲手勾，小朱不代勾。")
    q = question or ""
    if any(k in q for k in ("正确", "对不对", "合不合理", "靠谱")):
        lines.append(
            "计划「对不对」要对照本页阶段与需求要点；"
            "我不能替你签发「计划正确」，请你在计划区核对覆盖是否够。"
        )
    return "\n".join(lines)


def _field_any(fields: Dict[str, str], *keys: str) -> str:
    """从 pageData 文本字段取首个非空值（兼容中文标签与 camelCase）。

    Args:
        fields: _parse_page_data_fields 结果。
        *keys: 候选键名。
    """
    for k in keys:
        v = str(fields.get(k) or "").strip()
        if v:
            return v
    return ""


def _answer_delivery_plan_howto(page_data: str = "") -> str:
    """用页面实况直答「如何得到交付计划」——不经 LLM，避免背全链/把进场算进出计划。

    Args:
        page_data: 前端上报的 pageData 文本。
    """
    from core.harness.digital_human.platform_status_brief import _parse_page_data_fields

    fields = _parse_page_data_fields(page_data or "")
    name = _field_any(fields, "客户名", "customerName", "customername")
    has_c = _field_any(fields, "已选客户", "hasCustomer", "hascustomer")
    howto = _field_any(
        fields, "生成计划怎么做", "deliveryPlanHowTo", "deliveryplanhowto"
    )
    lines: List[str] = []
    selected = bool(name) and has_c not in ("否", "false", "False", "0", "")
    if selected:
        lines.append(f"当前已选客户「{name}」。")
    else:
        lines.append("先在「业务认知」选或新建客户，再打开「交付计划」。")
    if howto:
        # 页面 howto 已写清出计划路径；去掉可能夹带的进场长句干扰
        short = howto
        if "进场" in short and "生成计划" in short:
            # 只保留到生成计划
            for sep in ("。进场", "；进场", ".进场"):
                if sep in short:
                    short = short.split(sep, 1)[0] + "。"
                    break
        lines.append(short)
    else:
        lines.append(
            "打开「交付计划」页签 → 粘贴或上传需求（建议≥20字）→ 点「生成计划」。"
            "不必先跑问题重构。"
        )
    lines.append(
        "进场确认是计划生成之后的锁定，你这句问的是出计划，生成即可；"
        "后续页签等你追问再讲。域名显示名不是客户，勿把域名当可切客户。"
    )
    return "\n".join(lines)


def _answer_from_injected_page(page_data: str) -> str:
    """Compact recap of live audit fields. Not an intent classifier."""
    from core.harness.digital_human.platform_status_brief import (
        _parse_page_data_fields,
        scrub_audit_english,
    )

    fields = _parse_page_data_fields(page_data)
    issues = []
    for i in range(8):
        val = scrub_audit_english(str(fields.get(f"issue{i}") or "").strip())
        if val:
            issues.append(val)
    if not issues:
        return ""
    skill = str(fields.get("skillId") or fields.get("skillName") or "").strip()
    summary = str(fields.get("auditSummary") or "").strip()
    who = f"Skill `{skill}`" if skill else "本页"
    blob = " ".join(issues)
    lines = [f"{who} 审核" + (f"（{summary}）" if summary else "") + "。"]
    if any(k in blob for k in ("unrealized_side_effect", "inferred:upload")):
        lines.append("结论：说会真上传，但是 prompt、没绑 Tool/MCP。一键修不了这条。")
        lines.append("要真传：去装名称含 oss/upload 的 Tool 或 MCP，回来勾选保存。不要真传：点「改成只出文案」。")
    else:
        for it in issues[:3]:
            lines.append(it)
    if any(k in blob for k in ("missing_keywords", "triggers_too_few")):
        lines.append("警告可点「应用」，不能代替上面的错误。保存后再点「AI 审核」。")
    else:
        lines.append("改完保存，再点「AI 审核」。")
    return "\n".join(lines)


def _consultant_model_meta(user_text: str = "") -> dict:
    """Infer purpose from the question, then infra unified_pipeline.

    仅当 ``AIPLAT_DH_PURPOSE_BIND=1`` 且存在已批绑定模型时，顾问热路径优先用回执模型
   （不改全局 best_model_for_purpose）。
    """
    global _LAST_CONSULTANT_MODEL, _LAST_CONSULTANT_PURPOSE
    try:
        from core.harness.digital_human.consultant_purpose_bind import (
            active_consultant_bind_meta,
        )

        bind_meta = active_consultant_bind_meta()
        if bind_meta.get("bind_active") and bind_meta.get("model"):
            meta = {
                "model": str(bind_meta.get("model") or "").strip(),
                "model_purpose": str(bind_meta.get("model_purpose") or "auto").strip(),
                "dh_purpose_bind": True,
                "production_model_changed": False,
            }
            _LAST_CONSULTANT_MODEL = meta["model"]
            _LAST_CONSULTANT_PURPOSE = meta["model_purpose"]
            return meta
    except Exception:
        logger.debug("consultant purpose bind lookup failed", exc_info=True)

    msgs = [{"role": "user", "content": user_text}] if (user_text or "").strip() else None
    meta: dict = {}
    try:
        from core.harness.utils.model_injection import best_model_for_purpose_with_meta

        raw = best_model_for_purpose_with_meta("auto", messages=msgs)
        if isinstance(raw, dict):
            meta = raw
    except Exception:
        logger.debug("consultant model auto-select failed", exc_info=True)
    _LAST_CONSULTANT_MODEL = str(meta.get("model") or "").strip()
    _LAST_CONSULTANT_PURPOSE = str(meta.get("model_purpose") or "").strip()
    return meta


def _consultant_selected_model(user_text: str = "") -> str:
    return str(_consultant_model_meta(user_text).get("model") or "").strip()


def _consultant_status_frame(user_text: str) -> dict:
    """Thinking frame carries model + inferred purpose for the 小朱 header."""
    meta = _consultant_model_meta(user_text)
    frame: dict = {"type": "status", "data": "thinking"}
    model = str(meta.get("model") or "").strip()
    purpose = str(meta.get("model_purpose") or "").strip()
    if model:
        frame["model"] = model
    if purpose:
        frame["purpose"] = purpose
    return frame


def _ensure_consultant_llm(agent: object, user_text: str = "") -> str:
    """Bind a real infra adapter. Workspace agents keep model: auto until execute."""
    if agent is None:
        return ""
    conv = getattr(agent, "_conv_config", None)
    cfg = getattr(agent, "_config", None)
    md = getattr(cfg, "metadata", None) if cfg is not None else None
    if conv is not None and isinstance(md, dict):
        sp = str(md.get("system_prompt") or "").strip()
        if sp:
            conv.system_prompt = sp

    if not hasattr(agent, "_model") and not hasattr(agent, "set_model"):
        return ""
    try:
        from core.harness.utils.model_injection import ensure_agent_model

        meta = _consultant_model_meta(user_text)
        name = str(meta.get("model") or "").strip()
        if not name:
            return ""
        cur = getattr(agent, "_model", None)
        cur_name = ""
        if cur is not None:
            cur_name = str(
                getattr(cur, "model_name", None)
                or getattr(cur, "_model_name", None)
                or ""
            ).strip()
        purpose = str(meta.get("model_purpose") or "auto")
        if cur is not None and cur_name == name:
            return name
        logger.warning(
            "consultant LLM bind purpose=%s model=%s (was %s)",
            purpose,
            name,
            cur_name or "none",
        )
        ensure_agent_model(agent, model_name=name, force=bool(cur is not None))
        return name
    except Exception:
        logger.debug("consultant LLM bind failed", exc_info=True)
        return ""




# Cache Whisper model to avoid reloading per request

_whisper_model = None

_model_lock = asyncio.Lock()





async def _get_whisper():

    """Lazy-load Whisper model via InfraAudioAdapter."""

    global _whisper_model

    if _whisper_model is not None:

        return _whisper_model



    async with _model_lock:

        if _whisper_model is not None:

            return _whisper_model

        try:

            from core.harness.infrastructure.base_model_adapter import create_adapter

            adapter = create_adapter("audio")

            _whisper_model = adapter

        except Exception as e:

            logger.warning("Whisper adapter not available: %s", e)

            _whisper_model = False  # sentinel

        return _whisper_model





async def transcribe(audio_bytes: bytes) -> str:

    """Convert audio bytes to text using Whisper via InfraAudioAdapter.

    Args:
        audio_bytes: audio_bytes 参数。
    """

    whisper = await _get_whisper()

    if not whisper:

        return ""



    try:

        import tempfile

        # P1-3 修复: 前端 MediaRecorder 录的是 audio/webm（Chrome/Firefox），但临时文件
        # 一直用 .wav 后缀 → 解码器被扩展名误导。按字节魔数嗅探真实容器格式：
        #   webm/ogg/opus: 0x1A 0x45 0xDF 0xA3 (EBML)
        #   wav: RIFF....WAVE
        _suffix = ".wav"
        if audio_bytes[:4] == b"\x1a\x45\xdf\xa3":
            _suffix = ".webm"
        elif audio_bytes[:4] == b"OggS":
            _suffix = ".ogg"

        with tempfile.NamedTemporaryFile(suffix=_suffix, delete=False) as tmp:

            tmp.write(audio_bytes)

            tmp_path = tmp.name



        # Use the adapter's transcribe method

        if hasattr(whisper, "transcribe"):

            result = whisper.transcribe(tmp_path)

            # P0-2 修复: InfraAudioAdapter.transcribe 返回 List[Dict]（segment 列表），
            # 之前用 str(result) 会把整个列表序列化成 "[{'start_ms': ...}, ...]" 垃圾文本。
            # 正确做法: 按时间顺序拼接各 segment 的文本。
            if isinstance(result, list):
                text = "".join(
                    str(seg.get("text", "") or "") for seg in result
                    if isinstance(seg, dict)
                )
            elif isinstance(result, dict):
                text = str(result.get("text", "") or "")
            else:
                text = str(result or "")

        else:

            text = ""



        os.unlink(tmp_path)

        return text.strip() if text else ""



    except Exception as e:

        logger.warning("Transcription failed: %s", e)

        return ""





async def generate_answer(
    text: str,
    page_context="",
    session_id: str = "digital_human",
    page_data: str = "",
    tenant_id: str = DomainRouter.default_tenant(),
) -> Tuple[str, bytes]:
    """Platform consultant (text) with live status brief; optional TTS.

    Args:
        text: text 参数。
        page_context: page_context 参数。
        session_id: 会话 ID。
        page_data: page_data 参数。
        tenant_id: 租户 ID。
    """

    if not text.strip():
        return "", b""

    global _LAST_CONSULTANT_MODEL, _LAST_CONSULTANT_PURPOSE
    _LAST_CONSULTANT_MODEL = ""
    _LAST_CONSULTANT_PURPOSE = ""

    try:
        from core.harness.digital_human.consultant_personal import sanitize_tenant_id

        tenant_id = sanitize_tenant_id(tenant_id)
    except Exception:
        tenant_id = DomainRouter.default_tenant()

    import asyncio as _aio
    answer = ""
    brief = ""
    page_only_brief = False
    scope_note = ""

    # 进化提案口头批准/拒绝 / 准备试点提案（跳过 LLM）
    try:
        t_strip = (text or "").strip()
        # 去空白/标点后再匹配，避免「扫描领域进化。」「扫 描 领域进化」漏短路进 LLM
        t_cmd = re.sub(r"[\s\u3000、，,。.!！？?\-—–]+", "", t_strip)

        def _cmd_hit(*keys: str) -> bool:
            return any(k in t_strip or k in t_cmd for k in keys)

        if _cmd_hit("准备试点提案", "生成试点提案", "确保试点提案", "三试点提案"):
            from core.harness.digital_human.evolution_proposals import (
                ensure_pilot_config_proposals,
            )

            ens = ensure_pilot_config_proposals(tenant_id=str(tenant_id or "default"))
            reply = (
                f"已处理试点提案：新建 {len(ens.get('created') or [])}，"
                f"跳过 {len(ens.get('skipped') or [])}，"
                f"当前待批 {ens.get('pending')}。"
                "批准后只跑沙箱 Canary，不切全局路由。"
            )
            try:
                from core.harness.digital_human.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", reply, tenant_id=tenant_id)
            except Exception:
                logger.debug("ensure pilot trajectory failed", exc_info=True)
            return reply, b""

        if _cmd_hit(
            "扫描领域进化", "扫描三域进化", "领域进化扫描", "FDE评测知识进化"
        ):
            from core.harness.digital_human.domain_evolution_bridge import (
                scan_domain_evolution_proposals,
            )

            scan = scan_domain_evolution_proposals(
                tenant_id=str(tenant_id or "default"),
                use_fixtures_if_empty=False,
            )
            # 固定回执：勿走 LLM，勿 ACTION:navigate 到 FDE
            reply = (
                f"领域进化扫描完成：新建 {len(scan.get('created') or [])}，"
                f"跳过 {len(scan.get('skipped') or [])}，待批 {scan.get('pending')}。"
                "批准只写回执，不宣称 E5、不自动改生产。"
                "要看台账可去「进化运营」。"
            )
            try:
                from core.harness.digital_human.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", reply, tenant_id=tenant_id)
            except Exception:
                logger.debug("domain evolution scan trajectory failed", exc_info=True)
            return reply, b""

        # 「如何得到交付计划」：页面实况直答，不经 LLM（避免四步捆进场+背全链）
        if _asks_how_to_get_delivery_plan(t_strip):
            reply = _answer_delivery_plan_howto(page_data)
            try:
                from core.harness.digital_human.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", reply, tenant_id=tenant_id)
            except Exception:
                logger.debug("delivery plan howto trajectory failed", exc_info=True)
            return reply, b""

        # 「已生成计划，下一步/对不对」：另一条直答，禁止复读出计划教程
        if _asks_delivery_plan_followup(t_strip):
            reply = _answer_delivery_plan_followup(page_data, t_strip)
            try:
                from core.harness.digital_human.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", reply, tenant_id=tenant_id)
            except Exception:
                logger.debug("delivery plan followup trajectory failed", exc_info=True)
            return reply, b""

        if any(
            k in t_strip
            for k in ("申请绑定", "申请模型绑定", "绑定顾问模型", "生成绑定提案")
        ):
            from core.harness.digital_human.evolution_proposals import (
                propose_purpose_bind_from_latest,
            )

            pb = propose_purpose_bind_from_latest(
                tenant_id=str(tenant_id or "default"),
                session_id=session_id or "",
            )
            if pb.get("ok"):
                prop = pb.get("proposal") or {}
                reply = (
                    f"已生成顾问绑定回执待批「{prop.get('title') or prop.get('id')}」。"
                    "再批准后只写绑定回执；默认不改选模。"
                    "若要顾问热路径读取，需 AIPLAT_DH_PURPOSE_BIND=1。"
                )
            else:
                reply = (
                    f"未能申请绑定：{pb.get('reason')}。"
                    "需要先有已通过的 sft_promote 或已提交的策展微调 Job。"
                )
            try:
                from core.harness.digital_human.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", reply, tenant_id=tenant_id)
            except Exception:
                logger.debug("purpose bind propose trajectory failed", exc_info=True)
            return reply, b""

        if any(
            k in t_strip
            for k in (
                "申请人格基因",
                "生成人格提案",
                "申请顾问人格",
                "登记人格基因",
            )
        ):
            from core.harness.digital_human.consultant_persona_genome import (
                propose_consultant_persona_genes,
            )

            pb = propose_consultant_persona_genes(
                tenant_id=str(tenant_id or "default"),
                session_id=session_id or "",
            )
            if pb.get("ok"):
                prop = pb.get("proposal") or {}
                reply = (
                    f"已生成顾问人格基因待批「{prop.get('title') or prop.get('id')}」。"
                    "同意后只写口吻/白话档回执，不改生产选模。"
                )
            else:
                reply = f"未能生成人格提案：{pb.get('reason') or '未知原因'}。"
            try:
                from core.harness.digital_human.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", reply, tenant_id=tenant_id)
            except Exception:
                logger.debug("persona genome propose trajectory failed", exc_info=True)
            return reply, b""

        from core.harness.digital_human.evolution_proposals import (
            try_handle_evolution_utterance,
        )

        evo_handled = try_handle_evolution_utterance(text, actor=str(tenant_id or "user"))
        if evo_handled and evo_handled.get("handled"):
            reply = str(evo_handled.get("reply") or "已处理进化提案。")
            try:
                from core.harness.digital_human.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", reply, tenant_id=tenant_id)
            except Exception:
                logger.debug("evolution decide trajectory failed", exc_info=True)
            return reply, b""
    except Exception:
        logger.debug("evolution utterance path failed", exc_info=True)

    # Pure praise / short correction: rate prior turn; skip LLM for pure "讲得对"
    try:
        from core.harness.digital_human.trajectory_collector import (
            export_curated_sharegpt_dataset,
            infer_feedback_from_user,
            mark_feedback,
        )

        inferred_early = infer_feedback_from_user(text)
        if inferred_early and inferred_early.get("rating") == "good":
            mark_feedback(session_id, "good", tenant_id=tenant_id)
            try:
                from core.harness.digital_human.evolution_proposals import (
                    maybe_propose_from_feedback,
                )

                maybe_propose_from_feedback(
                    rating="good",
                    tenant_id=tenant_id,
                    session_id=session_id or "",
                )
            except Exception:
                logger.debug("evolution propose after verbal good failed", exc_info=True)
            export_curated_sharegpt_dataset(session_filter=session_id)
            try:
                from core.harness.digital_human.consultant_sft_loop import (
                    maybe_submit_digital_human_sft,
                )

                sft_r = maybe_submit_digital_human_sft()
                try:
                    from core.harness.digital_human.evolution_proposals import (
                        maybe_propose_sft_promote,
                    )

                    maybe_propose_sft_promote(sft_r)
                except Exception:
                    logger.debug("sft_promote after verbal good failed", exc_info=True)
            except Exception:
                logger.debug("auto sft after verbal good failed", exc_info=True)
            collect_ack = "收到，这条我会记成可用样本。"
            try:
                from core.harness.digital_human.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", collect_ack, tenant_id=tenant_id)
            except Exception:
                logger.debug("praise ack trajectory failed", exc_info=True)
            return collect_ack, b""
        if inferred_early and inferred_early.get("rating") == "bad":
            corr = inferred_early.get("correction") or ""
            mark_feedback(
                session_id,
                "bad",
                correction=corr,
                tenant_id=tenant_id,
            )
            try:
                from core.harness.digital_human.consultant_personal import (
                    remember_correction,
                )

                remember_correction(corr, tenant_id=tenant_id)
            except Exception:
                logger.debug("remember_correction on verbal bad failed", exc_info=True)
            try:
                from core.harness.digital_human.evolution_proposals import (
                    maybe_propose_from_feedback,
                )

                maybe_propose_from_feedback(
                    rating="bad",
                    correction=corr,
                    tenant_id=tenant_id,
                    session_id=session_id or "",
                )
            except Exception:
                logger.debug("evolution propose after verbal bad failed", exc_info=True)
            export_curated_sharegpt_dataset(session_filter=session_id)
            try:
                from core.harness.digital_human.consultant_sft_loop import (
                    maybe_submit_digital_human_sft,
                )

                sft_r = maybe_submit_digital_human_sft()
                try:
                    from core.harness.digital_human.evolution_proposals import (
                        maybe_propose_sft_promote,
                    )

                    maybe_propose_sft_promote(sft_r)
                except Exception:
                    logger.debug("sft_promote after verbal bad failed", exc_info=True)
            except Exception:
                logger.debug("auto sft after verbal bad failed", exc_info=True)
            # Continue to LLM so 小朱 can acknowledge + restate with correction in context
    except Exception:
        logger.debug("early feedback path failed", exc_info=True)

    try:
        from core.harness.digital_human.platform_status_brief import (
            build_platform_status_brief,
            is_inventory_question,
            mixed_intent_scope_note,
            use_page_only_brief,
        )
        page_only_brief = use_page_only_brief(text, page_data)
        scope_note = mixed_intent_scope_note(text, page_data)
        brief = build_platform_status_brief(
            page_context=page_context,
            page_data=page_data,
            include_inventory=not page_only_brief,
            name_limit=0 if is_inventory_question(text) else 12,
        )
    except Exception:
        logger.debug("platform status brief failed", exc_info=True)
        scope_note = ""

    try:
        from core.harness.meta.profile_registry import set_profile_override
        try:
            # Prefer consultant profile; fall back to digital_human if missing
            try:
                set_profile_override("platform_consultant", session_id=session_id)
            except Exception:
                set_profile_override("digital_human", session_id=session_id)
        except Exception:
            logger.debug("profile override failed", exc_info=True)

        from core.harness.integration import get_agent_registry as _get_discovery_registry
        from core.harness.interfaces import AgentContext

        registry = _get_discovery_registry()
        agent = registry.get("platform_consultant")
        agent_name = "platform_consultant"
        if agent is None:
            agent = registry.get("materials_chat")
            agent_name = "materials_chat"

        if agent is None:
            logger.warning("No consultant/materials_chat in registry — attempting materials_chat create")
            try:
                from core.api.core_facade import create_agent as _facade_create_agent
                from core.harness.interfaces import AgentConfig
                from core.harness.utils.model_injection import best_model_for_agent_type
                try:
                    _model = best_model_for_agent_type("materials_chat")
                except Exception as _e:
                    logger.warning("Model resolution failed (%s) — using empty model name", _e)
                    _model = ""
                agent = _facade_create_agent(
                    agent_type="materials_chat",
                    config=AgentConfig(
                        name="materials_chat",
                        model=_model,
                        temperature=0.4,
                        max_tokens=2000,
                        timeout=int(_agent_timeout_sec()),
                        max_retries=2,
                        metadata={"name": "materials_chat", "agent_type": "materials_chat"},
                    ),
                )
                agent_name = "materials_chat"
            except Exception as e:
                logger.warning("Direct MaterialsChatAgent creation failed: %s", e)
                agent = None

        if agent is None:
            logger.warning("No agent available — echo fallback")
            answer = f"收到: {text}"
        else:
            run_ctx = {"entity_type": "平台咨询顾问", "priority": "normal"}
            if page_data:
                run_ctx["page_data"] = page_data
            if isinstance(page_context, dict):
                run_ctx["current_page"] = page_context.get("route", "")
                run_ctx["current_page_label"] = page_context.get("label", "")
                run_ctx["current_page_group"] = page_context.get("group", "")
                if page_context.get("purpose"):
                    run_ctx["current_page_purpose"] = page_context.get("purpose")
            elif page_context:
                run_ctx["current_page"] = page_context

            # Hot-reload AGENT.md SOP when disk mtime changes (G8)
            try:
                from core.harness.digital_human.consultant_reload import (
                    refresh_consultant_prompt,
                )

                if agent_name == "platform_consultant":
                    refresh_consultant_prompt(agent, agent_id="platform_consultant")
            except Exception:
                logger.debug("consultant AGENT.md reload failed", exc_info=True)

            bound_model = _ensure_consultant_llm(agent, text)
            _LAST_CONSULTANT_MODEL = bound_model or ""

            dialogue = ""
            try:
                from core.harness.digital_human.trajectory_collector import (
                    format_session_dialogue,
                    recent_session_turns,
                )

                dialogue = format_session_dialogue(recent_session_turns(session_id, tenant_id=tenant_id))
            except Exception:
                logger.debug("session dialogue load failed", exc_info=True)
            about = ""
            try:
                from core.harness.digital_human.consultant_personal import load_personal_notes

                about = load_personal_notes(tenant_id=tenant_id)
            except Exception:
                logger.debug("personal notes load failed", exc_info=True)
            constitution = ""
            knowledge = ""
            try:
                from core.harness.digital_human.consultant_knowledge import (
                    build_on_demand_pack,
                    load_constitution_card,
                    page_data_has_glossary,
                )

                constitution = load_constitution_card()
                if not page_only_brief:
                    knowledge = build_on_demand_pack(
                        text,
                        page_has_glossary=page_data_has_glossary(page_data),
                    )
            except Exception:
                logger.debug("consultant knowledge pack failed", exc_info=True)
            user_payload = _consultant_user_payload(
                text,
                brief,
                dialogue,
                about,
                constitution,
                knowledge,
                scope_note=scope_note,
            )

            ctx = AgentContext(
                session_id=session_id,
                user_id="system",
                messages=[{"role": "user", "content": user_payload}],
                variables={
                    "message": user_payload,
                    "tenant_id": tenant_id,
                    "scope": {
                        "doc_kinds": "all",
                        "collection_id": "system_docs",
                    },
                    "_run_context": run_ctx,
                    "_coding_policy_profile": "off",
                    "_skip_claude_md": True,
                    "platform_status_brief": brief,
                    "_consultant_agent": agent_name,
                },
            )

            try:
                result = await _aio.wait_for(agent.execute(ctx), timeout=_agent_timeout_sec())
                if result.success:
                    out = result.output
                    if isinstance(out, dict):
                        answer = (
                            out.get("answer")
                            or out.get("final_answer")
                            or out.get("text")
                            or ""
                        )
                    else:
                        answer = str(out or "")
                    answer = (answer or "").strip() or "收到。"
                    answer = _polish_consultant_answer(answer)
                else:
                    answer = result.error or "抱歉，我不太明白"
                    answer = _polish_consultant_answer(answer)
                    logger.warning("Agent returned error: %s", answer)
            except _aio.TimeoutError:
                answer = "抱歉，处理超时了，请稍后再试。"
                logger.warning("Agent execution timed out after %.0fs", _agent_timeout_sec())

    except Exception as e:
        logger.warning("Agent generation failed: %s", e)
        answer = "抱歉，处理出错了。"

    off_topic = page_only_brief and _is_unasked_app_vs_agent_dump(answer, text)
    if _is_consultant_role_ack(answer) or off_topic:
        facts = _answer_from_injected_page(page_data)
        if facts:
            answer = facts
            logger.warning("consultant answered role/off-topic factory; used page facts")
        elif _is_consultant_role_ack(answer):
            answer = (
                "当前页材料在，但我没有解读出审核卡片。"
                "请在本页再点一次「AI 审核」后问我。"
            )
            logger.warning("consultant answered role instructions; used page facts")

    try:
        from core.harness.digital_human.consultant_knowledge import (
            ensure_generic_disclaimer,
            ensure_unreported_page_field_note,
        )

        answer = ensure_generic_disclaimer(answer, text, page_only=page_only_brief)
        answer = ensure_unreported_page_field_note(
            answer, text, page_data=page_data or ""
        )
    except Exception:
        logger.debug("consultant answer post-gates failed", exc_info=True)

    # TTS opt-in (default off — 小朱 text-only)
    audio = b""
    _tts_on = os.getenv("AIPLAT_DIGITAL_HUMAN_TTS", "false").lower() in ("1", "true", "yes")
    if _tts_on and answer:
        try:
            import asyncio as _aio_tts
            from core.harness.syscalls.tts import sys_tts_generate
            audio = await _aio_tts.wait_for(sys_tts_generate(answer), timeout=20.0)
        except Exception:
            logger.warning("TTS failed or timed out — returning text-only answer", exc_info=True)

    # Operational asks → governed handoff card (Factory / Governance), not silent chat success.
    try:
        from core.harness.digital_human.operational_handoff import append_handoff_action

        answer = append_handoff_action(answer, text)
    except Exception:
        logging.getLogger(__name__).debug("operational handoff annotate failed", exc_info=True)

    try:
        from core.harness.digital_human.trajectory_collector import collect_turn

        collect_turn(session_id, "user", text, tenant_id=tenant_id)
        collect_turn(session_id, "assistant", answer, tenant_id=tenant_id)
    except Exception:
        logging.getLogger(__name__).debug("generate_answer trajectory failed", exc_info=True)
    try:
        from core.harness.digital_human.consultant_personal import remember_from_turn

        remember_from_turn(text, answer, tenant_id=tenant_id)
    except Exception:
        logging.getLogger(__name__).debug("personal remember failed", exc_info=True)

    return answer, audio


async def voice_chat_handler(websocket, session_id: str = "digital_human"):

    """WebSocket handler: receive audio chunks → return { text, audio_base64 }.

    Args:
        websocket: websocket 参数。
        session_id: 会话 ID。
    """

    import base64



    audio_buffer = io.BytesIO()
    page_context = ""
    conn_session = session_id
    conn_page_data = ""
    conn_tenant = "default"

    try:

        async for raw in websocket.iter_text():

            try:

                msg = json.loads(raw)

            except json.JSONDecodeError:

                await websocket.send_text(json.dumps({"type": "error", "data": "invalid json"}))

                continue



            msg_type = msg.get("type", "")



            if msg_type == "audio":

                data = msg.get("data", "")

                if data:

                    audio_buffer.write(base64.b64decode(data))



            elif msg_type == "context":
                ctx_data = msg.get("data", "")
                if isinstance(ctx_data, dict):
                    page_context = ctx_data
                else:
                    page_context = ctx_data
                if msg.get("session"):
                    conn_session = str(msg.get("session"))[:64]
                if msg.get("tenant_id"):
                    try:
                        from core.harness.digital_human.consultant_personal import (
                            sanitize_tenant_id,
                        )

                        conn_tenant = sanitize_tenant_id(msg.get("tenant_id"))
                    except Exception:
                        conn_tenant = "default"
                if isinstance(ctx_data, dict) and ctx_data.get("data"):
                    conn_page_data = str(ctx_data["data"])[:1400]
                try:
                    meta = _consultant_model_meta("")
                    idle = {"type": "status", "data": "idle"}
                    if meta.get("model"):
                        idle["model"] = str(meta.get("model"))
                    if meta.get("model_purpose"):
                        idle["purpose"] = str(meta.get("model_purpose"))
                    if idle.get("model"):
                        await websocket.send_text(json.dumps(idle))
                except Exception:
                    logger.debug("consultant model chip on context failed", exc_info=True)

            elif msg_type == "feedback":
                if msg.get("session"):
                    conn_session = str(msg.get("session"))[:64]
                rating = str(msg.get("rating") or msg.get("data") or "").strip().lower()
                correction = str(msg.get("correction") or "").strip()
                try:
                    from core.harness.digital_human.trajectory_collector import (
                        export_curated_sharegpt_dataset,
                        mark_feedback,
                    )

                    result = mark_feedback(conn_session, rating, correction=correction, tenant_id=conn_tenant)
                    if result.get("ok") and rating == "bad" and correction:
                        try:
                            from core.harness.digital_human.consultant_personal import (
                                remember_correction,
                            )

                            remember_correction(correction, tenant_id=conn_tenant)
                        except Exception:
                            logger.debug(
                                "remember_correction on feedback failed",
                                exc_info=True,
                            )
                    proposal_id = ""
                    if result.get("ok") and rating in ("good", "bad"):
                        try:
                            from core.harness.digital_human.evolution_proposals import (
                                maybe_propose_from_feedback,
                                maybe_propose_sft_promote,
                            )

                            prop = maybe_propose_from_feedback(
                                rating=rating,
                                correction=correction,
                                tenant_id=conn_tenant,
                                session_id=conn_session,
                            )
                            if prop.get("ok") and prop.get("proposal"):
                                proposal_id = str(prop["proposal"].get("id") or "")
                        except Exception:
                            logger.debug(
                                "evolution propose after feedback failed",
                                exc_info=True,
                            )
                        export_curated_sharegpt_dataset(session_filter=conn_session)
                        try:
                            from core.harness.digital_human.consultant_sft_loop import (
                                maybe_submit_digital_human_sft,
                            )

                            sft_r = maybe_submit_digital_human_sft()
                            try:
                                from core.harness.digital_human.evolution_proposals import (
                                    maybe_propose_sft_promote,
                                )

                                maybe_propose_sft_promote(sft_r)
                            except Exception:
                                logger.debug(
                                    "sft_promote after feedback failed",
                                    exc_info=True,
                                )
                        except Exception:
                            logger.debug(
                                "auto sft after feedback failed",
                                exc_info=True,
                            )
                    ack = {
                        "type": "feedback_ack",
                        "ok": bool(result.get("ok")),
                        **{k: v for k, v in result.items() if k != "ok"},
                    }
                    if proposal_id:
                        ack["proposal_id"] = proposal_id
                    await websocket.send_text(json.dumps(ack))
                except Exception as e:
                    logger.debug("feedback mark failed", exc_info=True)
                    await websocket.send_text(
                        json.dumps({"type": "feedback_ack", "ok": False, "error": str(e)[:120]})
                    )

            elif msg_type == "evolution_decide":
                decision = str(msg.get("decision") or msg.get("data") or "").strip()
                proposal_id = str(msg.get("proposal_id") or "").strip()
                index_raw = msg.get("index")
                try:
                    from core.harness.digital_human.evolution_proposals import (
                        decide_evolution_proposal,
                        pending_human_gate_count,
                    )

                    idx = int(index_raw) if index_raw is not None and str(index_raw).strip() else None
                    decided = decide_evolution_proposal(
                        decision=decision,
                        proposal_id=proposal_id,
                        index=idx,
                        actor=str(conn_tenant or "user"),
                    )
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "evolution_decide_ack",
                                "ok": bool(decided.get("ok")),
                                "pending": pending_human_gate_count(),
                                **{
                                    k: v
                                    for k, v in decided.items()
                                    if k != "ok" and k != "proposal"
                                },
                                "proposal": decided.get("proposal"),
                                "production_model_changed": False,
                            },
                            default=str,
                        )
                    )
                except Exception as e:
                    logger.debug("evolution_decide failed", exc_info=True)
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "evolution_decide_ack",
                                "ok": False,
                                "error": str(e)[:120],
                                "production_model_changed": False,
                            }
                        )
                    )

            elif msg_type == "evolution_list":
                try:
                    from core.harness.digital_human.evolution_proposals import (
                        list_evolution_proposals,
                        pending_human_gate_count,
                        slim_evolution_proposal_for_ui,
                    )

                    pending = list_evolution_proposals(status="HUMAN_GATE", limit=20)
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "evolution_list_ack",
                                "ok": True,
                                "pending": pending_human_gate_count(),
                                "proposals": [
                                    slim_evolution_proposal_for_ui(p) for p in pending
                                ],
                            },
                            ensure_ascii=False,
                        )
                    )
                except Exception as e:
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "evolution_list_ack",
                                "ok": False,
                                "error": str(e)[:120],
                            }
                        )
                    )

            elif msg_type == "evolution_scan":
                try:
                    from core.harness.digital_human.domain_evolution_bridge import (
                        scan_domain_evolution_proposals,
                    )
                    from core.harness.digital_human.evolution_proposals import (
                        list_evolution_proposals,
                        pending_human_gate_count,
                        slim_evolution_proposal_for_ui,
                    )

                    scan = scan_domain_evolution_proposals(
                        tenant_id=str(conn_tenant or "default"),
                        use_fixtures_if_empty=False,
                    )
                    pending = list_evolution_proposals(status="HUMAN_GATE", limit=20)
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "evolution_scan_ack",
                                "ok": True,
                                "created": scan.get("created") or [],
                                "skipped": scan.get("skipped") or [],
                                "live": scan.get("live") or {},
                                "pending": pending_human_gate_count(),
                                "e5_claimed": False,
                                "production_write": False,
                                "proposals": [
                                    slim_evolution_proposal_for_ui(p) for p in pending
                                ],
                            },
                            ensure_ascii=False,
                            default=str,
                        )
                    )
                except Exception as e:
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "evolution_scan_ack",
                                "ok": False,
                                "error": str(e)[:120],
                                "e5_claimed": False,
                            }
                        )
                    )

            elif msg_type == "text":

                user_text = msg.get("data", "")
                if msg.get("session"):
                    conn_session = str(msg.get("session"))[:64]
                if msg.get("tenant_id"):
                    try:
                        from core.harness.digital_human.consultant_personal import (
                            sanitize_tenant_id,
                        )

                        conn_tenant = sanitize_tenant_id(msg.get("tenant_id"))
                    except Exception:
                        conn_tenant = "default"

                try:
                    await websocket.send_text(json.dumps(_consultant_status_frame(user_text)))
                except Exception:  # noqa: cleanup-best-effort
                    pass

                answer, audio = await generate_answer(
                    user_text,
                    page_context,
                    session_id=conn_session,
                    page_data=conn_page_data,
                    tenant_id=conn_tenant,
                )

                # Send text immediately so UI unlocks even if audio is empty
                resp = {
                    "type": "answer",
                    "text": answer,
                    "audio": base64.b64encode(audio).decode() if audio else "",
                    "format": "wav",
                    "model": _LAST_CONSULTANT_MODEL,
                }
                if _LAST_CONSULTANT_PURPOSE:
                    resp["purpose"] = _LAST_CONSULTANT_PURPOSE
                await websocket.send_text(json.dumps(resp))



            elif msg_type == "end":

                # Finalize audio buffer and transcribe

                audio_bytes = audio_buffer.getvalue()

                if audio_bytes:

                    text = await transcribe(audio_bytes)

                    await websocket.send_text(json.dumps({"type": "text", "data": text}))

                    if text:
                        try:
                            await websocket.send_text(json.dumps(_consultant_status_frame(text)))
                        except Exception:  # noqa: cleanup-best-effort
                            pass
                        answer, audio = await generate_answer(
                            text,
                            page_context,
                            session_id=conn_session,
                            page_data=conn_page_data,
                            tenant_id=conn_tenant,
                        )
                        resp = {
                            "type": "answer",
                            "text": answer,
                            "audio": base64.b64encode(audio).decode() if audio else "",
                            "format": "wav",
                            "model": _LAST_CONSULTANT_MODEL,
                        }
                        if _LAST_CONSULTANT_PURPOSE:
                            resp["purpose"] = _LAST_CONSULTANT_PURPOSE
                        await websocket.send_text(json.dumps(resp))



    except Exception as e:

        logger.warning("Voice chat handler error: %s", e)

        try:

            await websocket.send_text(json.dumps({"type": "error", "data": str(e)[:200]}))

        except Exception:

            logging.getLogger(__name__).debug('voice_chat_handler failed', exc_info=True)

    finally:

        # 会话结束：优先导出已评分/纠正的策展样本（噪音全量导出留给手动 export_sharegpt_dataset）。
        # 同时确保 FineTune 种子包存在（idempotent；已有文件则跳过）。
        try:
            from core.harness.digital_human.trajectory_collector import (
                export_curated_sharegpt_dataset,
                export_seed_sharegpt_dataset,
            )

            export_curated_sharegpt_dataset(session_filter=conn_session)
            export_seed_sharegpt_dataset()
            try:
                from core.harness.digital_human.consultant_sft_loop import (
                    maybe_submit_digital_human_sft,
                )

                maybe_submit_digital_human_sft()
            except Exception:
                logging.getLogger(__name__).debug(
                    "auto sft on session end failed", exc_info=True
                )
        except Exception:
            logging.getLogger(__name__).debug('trajectory export failed', exc_info=True)
