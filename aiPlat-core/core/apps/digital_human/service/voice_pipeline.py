"""顾问答问管线（文字主路径）。

主路径：WS `text`/`context` → `generate_answer` → 口令 / 简报 / Agent（DOM+pageData+知识）。
浮层与 `/workspace/xiaozhu` 均 `textOnly: true`（见 RUNTIME G10）。
context.dom = 结构化页面地图；context.data = pageData 文本实况（不含名词表/答法包）。

ASR（`transcribe` / Whisper）与 TTS（`AIPLAT_DIGITAL_HUMAN_TTS`）保留兼容，**冻结**：
顾问业务改动勿触碰；需要动语音时单独开任务并更新 RUNTIME。
"""

from __future__ import annotations



import asyncio

import json

import logging

import os

import re

import io

from typing import Any, AsyncIterator, Dict, List, Optional, Tuple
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


_DEFAULT_CONSULTANT_SKILLS = (
    "analyze_page",
    "query_platform_knowledge",
    "answer_verify",
)


def _read_agent_required_skills(agent_id: str = "platform_consultant") -> List[str]:
    """从磁盘 AGENT.md 读 required_skills；失败则用顾问默认集。

    Args:
        agent_id: Agent 目录名。
    """
    try:
        from core.apps.digital_human.service.consultant_reload import agent_md_path

        raw = agent_md_path(agent_id).read_text(encoding="utf-8")
        if not raw.startswith("---"):
            return list(_DEFAULT_CONSULTANT_SKILLS)
        parts = raw.split("---", 2)
        if len(parts) < 3:
            return list(_DEFAULT_CONSULTANT_SKILLS)
        import yaml

        fm = yaml.safe_load(parts[1]) or {}
        if not isinstance(fm, dict):
            return list(_DEFAULT_CONSULTANT_SKILLS)
        req = fm.get("required_skills") or fm.get("skills") or []
        out = [str(x).strip() for x in req if str(x).strip()]
        return out or list(_DEFAULT_CONSULTANT_SKILLS)
    except Exception:
        logger.debug("read required_skills failed", exc_info=True)
        return list(_DEFAULT_CONSULTANT_SKILLS)


def bind_consultant_required_skills(
    agent: Any,
    *,
    agent_id: str = "platform_consultant",
) -> List[str]:
    """把 AGENT.md required_skills 绑到 agent，避免无 Skill 直出 LLM。

    Args:
        agent: 顾问 Agent 实例（需 ``add_skill``）。
        agent_id: 用于读磁盘声明。

    Returns:
        成功解析的 skill 名列表（供 AgentContext.skills）。
    """
    names = _read_agent_required_skills(agent_id)
    if not names:
        return []
    try:
        from core.apps.skills import get_skill_registry

        reg = get_skill_registry()
        # 确保工作区子目录 Skill 已发现（含 handler）
        if hasattr(reg, "seed_for_platform"):
            try:
                # 仅补缺：已注册则 get 命中
                missing = [n for n in names if reg.get(n) is None]
                if missing:
                    reg.seed_for_platform()
            except Exception:
                logger.debug("skill seed_for_platform failed", exc_info=True)
        bound: List[str] = []
        existing = []
        try:
            existing = list(getattr(agent, "get_skills", lambda: [])() or [])
        except Exception:
            existing = list(getattr(agent, "_skills", None) or [])
        existing_names = {
            str(getattr(s, "name", "") or getattr(getattr(s, "_config", None), "name", "") or "")
            for s in existing
        }
        for name in names:
            sk = reg.get(name) if hasattr(reg, "get") else None
            if sk is None:
                logger.warning("consultant skill not in registry: %s", name)
                continue
            if name in existing_names:
                bound.append(name)
                continue
            if hasattr(agent, "add_skill"):
                agent.add_skill(sk)
                bound.append(name)
                existing_names.add(name)
        return bound
    except Exception:
        logger.debug("bind_consultant_required_skills failed", exc_info=True)
        return []


_NO_MODEL_USER_MSG = (
    "当前没有可用的对话模型。请先在「模型管理」启用至少一个聊天模型，再回来问我。"
)

# 为何：模型常写「### 步骤1 分析关键约束」无冒号，或「可能角度」「取舍」缩写——旧正则漏剥。
_CONSULTANT_COT_HEAD = re.compile(
    r"(?m)^(?:#{1,6}\s*)?(?:步骤\s*\d+\s*[:：]?\s*.*(?:分析|约束|解读|方案|比较|结论|取舍|角度)|"
    r"可能的?(?:解读|回答)?角度|方案比较|比较取舍|(?:^|\s)取舍\s*$)"
)
_CONSULTANT_CONCLUSION = re.compile(
    r"(?m)^(?:#{1,6}\s*)?(?:\*{0,2})?(?:步骤\s*\d+\s*[:：]?\s*)?结论(?:\*{0,2})?\s*[:：]?\s*$"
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
        or "可能角度" in head
        or "比较取舍" in head
        or "分析问题关键约束" in head
        or "分析关键约束" in head
        or bool(re.search(r"(?m)^#{1,6}\s*步骤\s*\d+", head))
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
            r"(?m)^#{1,6}\s*步骤\s*\d+\s*[:：]?.*\n?",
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
        "选业务域 → 问题重构 → 验证价值 → 平台离线包 → 评测护栏 → 验收移交 → 运营监控",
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
    (re.compile(r"seed_qa"), "标准答法纠偏"),
    (re.compile(r"\bpayload\b", re.I), "提案详情"),
    (re.compile(r"approved_seed_qa"), "标准答法库"),
    (re.compile(r"\bscaffold(?:ing|ed)?\b", re.I), "按模板建骨架"),
    (re.compile(r"金标(?:库|问答|纠偏)?"), "标准答法"),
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
    (re.compile(r"\bhasDomain\b"), "已选业务域"),
    (re.compile(r"建议主本体"), "建议业务域"),
    (re.compile(r"主本体"), "业务域"),
    (re.compile(r"已选评估域"), "已选业务域"),
    (re.compile(r"②\s*评估域"), "② 选业务域"),
    (re.compile(r"(?<![\u4e00-\u9fff])评估域(?![\u4e00-\u9fff])"), "业务域"),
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
    polished = _soften_consultant_jargon(
        _strip_consultant_cot(_rewrite_empty_model_answer(text))
    )
    # 为什么：泄漏块留给 verify 闸强制重答/降级；此处只剥常见前缀，避免 polish 假装已定稿。
    try:
        from core.apps.digital_human.service.answer_chain import is_page_analysis_leak

        if is_page_analysis_leak(polished):
            logger.warning("consultant answer looks like page-analysis leak")
    except Exception:
        logger.debug("page-analysis leak check skipped", exc_info=True)
    return polished


def _answer_verify_enabled() -> bool:
    """是否启用出答强制核对（默认开；AIPLAT_XIAOZHU_ANSWER_VERIFY=0 关闭）。"""
    return str(os.getenv("AIPLAT_XIAOZHU_ANSWER_VERIFY") or "1").strip().lower() not in (
        "0",
        "false",
        "off",
    )


def _extract_agent_answer_text(result: Any) -> str:
    """从 Agent execute 结果抽出答复正文。

    Args:
        result: agent.execute 返回值。
    """
    if result is None:
        return ""
    if getattr(result, "success", False):
        out = getattr(result, "output", None)
        if isinstance(out, dict):
            return str(
                out.get("answer")
                or out.get("final_answer")
                or out.get("text")
                or ""
            ).strip()
        return str(out or "").strip()
    return str(getattr(result, "error", None) or "").strip()


async def _enforce_answer_verify_with_retry(
    *,
    agent: Any,
    agent_name: str,
    question: str,
    answer: str,
    page_data: str,
    user_payload: str,
    skill_names: List[str],
    run_ctx: Dict[str, Any],
    session_id: str,
    tenant_id: str,
    brief: str,
    page_map: Optional[Dict[str, Any]] = None,
    ask_spec: Any = None,
) -> str:
    """Agent 首轮答后强制核对；失败则注入 retry_hint 再执行一次，仍失败诚实降级。

    Args:
        agent: 已绑定 Skill 的顾问 Agent。
        agent_name: 注册名（仅 platform_consultant 强制）。
        question: 用户原问。
        answer: 首轮已 polish 的答复。
        page_data: 本轮 pageData。
        user_payload: 首轮 user 载荷。
        skill_names: 已绑定 skill 名。
        run_ctx: _run_context。
        session_id: 会话 ID。
        tenant_id: 租户。
        brief: 平台简报。
        page_map: 结构化 DOM。
        ask_spec: 本轮锁定 AskSpec（与 prompt 同源；来自 turn_plan）。
    """
    if not _answer_verify_enabled() or agent_name != "platform_consultant":
        return answer
    try:
        from core.apps.digital_human.service.answer_chain import (
            apply_answer_verify_gate,
            should_enforce_answer_verify,
        )
        from core.harness.interfaces import AgentContext
    except Exception:
        logger.debug("answer_verify import failed", exc_info=True)
        return answer

    if not should_enforce_answer_verify(question, page_data, ask_spec=ask_spec):
        return answer

    from core.apps.digital_human.service.answer_chain import run_verify_bundle

    first = run_verify_bundle(
        question=question,
        answer=answer,
        page_data=page_data,
        evidence=page_data,
        page_map=page_map,
        ask_spec=ask_spec,
    )
    if first.get("ok"):
        return answer

    hint = str(first.get("retry_hint") or "").strip()
    retry_answer: Optional[str] = None
    if hint:
        retry_payload = f"{user_payload}\n\n{hint}".strip()
        ctx_retry = AgentContext(
            session_id=session_id,
            user_id="system",
            messages=[{"role": "user", "content": retry_payload}],
            skills=list(skill_names),
            variables={
                "message": retry_payload,
                "tenant_id": tenant_id,
                "page_data": page_data or "",
                "page_map": page_map if isinstance(page_map, dict) else {},
                "question": question,
                "scope": {
                    "doc_kinds": "all",
                    "collection_id": "system_docs",
                },
                "_run_context": run_ctx,
                "_coding_policy_profile": "off",
                "_skip_claude_md": True,
                "platform_status_brief": brief,
                "_consultant_agent": agent_name,
                "_answer_verify_retry": True,
            },
        )
        try:
            result2 = await asyncio.wait_for(
                agent.execute(ctx_retry), timeout=_agent_timeout_sec()
            )
            polished = _polish_consultant_answer(
                _extract_agent_answer_text(result2) or ""
            )
            retry_answer = polished or None
        except Exception:
            logger.warning("answer_verify retry execute failed", exc_info=True)
            retry_answer = None

    final = apply_answer_verify_gate(
        question=question,
        answer=answer,
        page_data=page_data,
        evidence=page_data,
        retry_answer=retry_answer,
        page_map=page_map,
        ask_spec=ask_spec,
    )
    if not final.get("ok"):
        logger.warning(
            "answer_verify failed after retry ask_type=%s gaps=%s used_fallback=%s",
            final.get("ask_type"),
            final.get("gaps"),
            final.get("used_fallback"),
        )
    return str(final.get("final_answer") or answer)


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
    from core.apps.digital_human.service.platform_status_brief import asks_app_vs_agent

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


def _working_memory_has_session(session_id: str) -> bool:
    """MemoryManager Working 是否已有本会话消息（ReAct 将注入，payload 宜短）。

    Args:
        session_id: 会话 ID。
    """
    sid = (session_id or "").strip()
    if not sid:
        return False
    try:
        from core.harness.memory.manager import get_memory_manager

        mgr = get_memory_manager()
        if mgr is None:
            return False
        msgs = mgr._working.get_context(session_id=sid) or []
        return len(msgs) > 0
    except Exception:
        logger.debug("working memory session probe failed", exc_info=True)
        return False


def _payload_dialogue_for_session(
    *,
    session_id: str,
    tenant_id: str = "",
    dialogue_early: str = "",
) -> str:
    """主答 payload 用会话指代：Working 已有则极短/空；否则回退轨迹对话。

    Args:
        session_id: 会话 ID。
        tenant_id: 租户。
        dialogue_early: 管线前半已加载的对话。
    """
    if _working_memory_has_session(session_id):
        # 留一句提示即可；完整 Working 由 build_context 注入
        early = (dialogue_early or "").strip()
        if early:
            return early[:400] + ("…" if len(early) > 400 else "")
        return ""
    dialogue = (dialogue_early or "").strip()
    if dialogue:
        return dialogue
    try:
        from core.apps.digital_human.service.trajectory_collector import (
            format_session_dialogue,
            recent_session_turns,
        )

        return format_session_dialogue(
            recent_session_turns(session_id, tenant_id=tenant_id)
        )
    except Exception:
        logger.debug("session dialogue load failed", exc_info=True)
        return ""


def _consultant_user_payload(
    question: str,
    brief: str,
    dialogue: str = "",
    about: str = "",
    constitution: str = "",
    knowledge: str = "",
    scope_note: str = "",
    page_analysis: str = "",
    domain_context: str = "",
) -> str:
    """Assemble payload with preference chain then fact chain (物理分区).

    偏好链：本会话刚才（指代）+ 关于你（笔记）。
    事实链：析页 → 受控知识 → 平台实况/当前页（无心智卡权威源）。
    域参考：ContextBus slim（术语/本体）；不得盖过 pageData。
    会话轨迹不复制平台事实断言；需事实时以本轮 brief 为准。

    Args:
        question: current user utterance.
        brief: platform / page brief.
        dialogue: recent session turns (preference/deixis only).
        about: personal notes.
        constitution: 兼容旧调用；顾问热路径恒传空（闭集已移除 constitution）。
        knowledge: on-demand CAPABILITIES / wiki pack.
        scope_note: optional mixed-intent / page_only scope hint.
        page_analysis: analyze_page 结构化短文。
        domain_context: ContextBus slim 域参考块（可空）。
    """
    q = (question or "").strip()
    d = (dialogue or "").strip()
    a = (about or "").strip()
    c = (constitution or "").strip()
    k = (knowledge or "").strip()
    b = (brief or "").strip()
    n = (scope_note or "").strip()
    pa = (page_analysis or "").strip()
    dc = (domain_context or "").strip()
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
        parts.extend(
            [
                "",
                "=== 偏好链（称呼/风格/本会话指代；非平台事实源；"
                "上轮举例值禁止当成本轮表单/页面事实）===",
            ]
        )
        parts.extend(pref)
    # Fact chain (what is true / how to operate on platform).
    fact: List[str] = []
    if pa:
        fact.append(pa)
    if c:
        fact.append(c)
    if k:
        fact.append(k)
    if b:
        fact.append(b)
    if fact:
        parts.extend(
            [
                "",
                "=== 事实链（证据闭集：只能肯定本链已出现的字段与值；"
                "没有的写「本轮证据未见」；冲突以画面/page 为准；"
                "库存类待办仅当本链含库存段且用户在问平台状态时可用）===",
            ]
        )
        parts.extend(fact)
    # 为什么：走 ContextBus 入口记账；放在事实链之后，标签已声明不得盖过 pageData
    if dc:
        parts.extend(["", dc])
    return "\n".join(parts).strip()


def _answer_from_injected_page(page_data: str) -> str:
    """Compact recap of live audit fields. Not an intent classifier."""
    from core.apps.digital_human.service.platform_status_brief import (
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
        from core.apps.digital_human.service.consultant_purpose_bind import (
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




# G10 冻结：顾问 UI 不用 ASR；缓存仅服务遗留 audio 消息路径。
_whisper_model = None
_model_lock: Optional[asyncio.Lock] = None


def _whisper_lock() -> asyncio.Lock:
    """延迟建 Lock，避免模块 import 时无 event loop（Py3.9）。"""
    global _model_lock
    if _model_lock is None:
        _model_lock = asyncio.Lock()
    return _model_lock


async def _get_whisper():
    """Lazy-load Whisper（G10 冻结路径；顾问 textOnly 不调用）。"""

    global _whisper_model

    if _whisper_model is not None:

        return _whisper_model



    async with _whisper_lock():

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
    """音频转写（G10 冻结：仅 WS `audio` 消息；顾问 textOnly 不走此路）。

    Args:
        audio_bytes: 原始录音字节。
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
    actor_id: str = "",
    scopes: Optional[list] = None,
    page_map: Optional[Dict[str, Any]] = None,
) -> Tuple[str, bytes, Dict[str, Any]]:
    """Platform consultant (text) with live status brief; optional TTS.

    Args:
        text: text 参数。
        page_context: page_context 参数。
        session_id: 会话 ID。
        page_data: pageData 文本实况（不含 DOM JSON SSOT）。
        tenant_id: 租户 ID。
        actor_id: 登录主体（进化命令必需；空则进化口令 denied）。
        scopes: 权限 scope 列表。
        page_map: 结构化 DOM（context.dom）；优先于从 page_data 解析。

    Returns:
        (answer, audio_bytes, meta)；meta 含 citations / audit（依据审计）。
    """

    if not text.strip():
        return "", b"", {}

    global _LAST_CONSULTANT_MODEL, _LAST_CONSULTANT_PURPOSE
    _LAST_CONSULTANT_MODEL = ""
    _LAST_CONSULTANT_PURPOSE = ""

    try:
        from core.apps.digital_human.service.consultant_personal import sanitize_tenant_id

        tenant_id = sanitize_tenant_id(tenant_id)
    except Exception:
        tenant_id = DomainRouter.default_tenant()

    import asyncio as _aio
    answer = ""
    brief = ""
    page_only_brief = False
    scope_note = ""
    lookup_sources: List[str] = []
    constitution_card = ""
    answer_meta: Dict[str, Any] = {}

    # 为什么：已拆除人工答法包短路；下一步/去向/删清/词义一律 Agent+DOM+pageData+知识层

    # A0：进化口令 → 薄 dispatch（禁止本文件堆业务 if）
    try:
        from core.apps.digital_human.service.consultant_command_dispatch import (
            DispatchContext,
            try_dispatch_utterance,
        )

        evo_out = try_dispatch_utterance(
            text,
            DispatchContext(
                actor_id=str(actor_id or "").strip(),
                tenant_id=str(tenant_id or "default"),
                scopes=list(scopes or []),
                session_id=session_id or "",
                text=text,
            ),
        )
        if evo_out is not None:
            reply = str(evo_out.get("reply") or "已处理。")
            try:
                from core.apps.digital_human.service.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", reply, tenant_id=tenant_id)
            except Exception:
                logger.debug("consultant command trajectory failed", exc_info=True)
            return reply, b"", {}
    except Exception:
        logger.debug("consultant command dispatch path failed", exc_info=True)

    # Pure praise / short correction: rate prior turn; skip LLM for pure "讲得对"
    try:
        from core.apps.digital_human.service.trajectory_collector import (
            export_curated_sharegpt_dataset,
            infer_feedback_from_user,
            mark_feedback,
        )

        inferred_early = infer_feedback_from_user(text)
        if inferred_early and inferred_early.get("rating") == "good":
            mark_feedback(session_id, "good", tenant_id=tenant_id)
            try:
                from core.apps.digital_human.service.evolution_proposals import (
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
                from core.apps.digital_human.service.consultant_sft_loop import (
                    maybe_submit_digital_human_sft,
                )

                sft_r = maybe_submit_digital_human_sft()
                try:
                    from core.apps.digital_human.service.evolution_proposals import (
                        maybe_propose_sft_promote,
                    )

                    maybe_propose_sft_promote(sft_r)
                except Exception:
                    logger.debug("sft_promote after verbal good failed", exc_info=True)
            except Exception:
                logger.debug("auto sft after verbal good failed", exc_info=True)
            collect_ack = "收到，这条我会记成可用样本。"
            try:
                from core.apps.digital_human.service.trajectory_collector import collect_turn

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", collect_ack, tenant_id=tenant_id)
            except Exception:
                logger.debug("praise ack trajectory failed", exc_info=True)
            return collect_ack, b"", {}
        if inferred_early and inferred_early.get("rating") == "bad":
            corr = inferred_early.get("correction") or ""
            mark_feedback(
                session_id,
                "bad",
                correction=corr,
                tenant_id=tenant_id,
            )
            try:
                from core.apps.digital_human.service.consultant_personal import (
                    remember_correction,
                )

                remember_correction(corr, tenant_id=tenant_id)
            except Exception:
                logger.debug("remember_correction on verbal bad failed", exc_info=True)
            try:
                from core.apps.digital_human.service.evolution_proposals import (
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
                from core.apps.digital_human.service.consultant_sft_loop import (
                    maybe_submit_digital_human_sft,
                )

                sft_r = maybe_submit_digital_human_sft()
                try:
                    from core.apps.digital_human.service.evolution_proposals import (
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

    # 一轮理解契约：澄清+选源+粗意图（consult_turn_plan）；失败再回退旧双路径
    screen_howto = False
    skill_hint = ""
    inject_page = True
    turn_plan = None
    ask_spec_locked = None
    dialogue_early = ""
    try:
        from core.apps.digital_human.service.trajectory_collector import (
            format_session_dialogue,
            recent_session_turns,
        )

        dialogue_early = format_session_dialogue(
            recent_session_turns(session_id, tenant_id=tenant_id)
        )
    except Exception:
        logger.debug("early dialogue load failed", exc_info=True)

    try:
        from core.apps.digital_human.service.consult_turn_plan import (
            decide_consult_turn_plan,
            format_clarify_from_turn_plan,
            turn_plan_to_ask_spec,
            turn_plan_to_lookup,
        )
        from core.apps.digital_human.service.lookup_plan import (
            default_lookup_plan,
            format_lookup_hint,
            resolve_consult_injection,
        )
        from core.apps.digital_human.service.page_guides import is_screen_howto_question
        from core.apps.digital_human.service.platform_status_brief import (
            build_platform_status_brief,
            is_inventory_question,
            mixed_intent_scope_note,
        )

        turn_plan = await decide_consult_turn_plan(
            text,
            dialogue=dialogue_early,
            page_data=page_data or "",
            session_id=session_id or "",
        )
        if turn_plan.action == "ask":
            reply = format_clarify_from_turn_plan(turn_plan)
            try:
                from core.apps.digital_human.service.trajectory_collector import (
                    collect_turn,
                )

                collect_turn(session_id, "user", text, tenant_id=tenant_id)
                collect_turn(session_id, "assistant", reply, tenant_id=tenant_id)
            except Exception:
                logger.debug("turn_plan clarify trajectory failed", exc_info=True)
            return reply, b"", {
                "clarify": True,
                "clarify_options": list(turn_plan.options or []),
                "turn_plan": {
                    "ask_type": turn_plan.ask_type,
                    "sources": list(turn_plan.sources or []),
                    "interpreted_ask": turn_plan.interpreted_ask,
                    "evidence_focus": list(turn_plan.evidence_focus or []),
                    "fallback": bool(turn_plan.fallback),
                },
            }

        lookup = turn_plan_to_lookup(turn_plan)
        lookup_sources = list(lookup.sources or [])
        lookup_fallback = bool(lookup.fallback)
        if not lookup_sources:
            lookup = default_lookup_plan(reason="empty_sources")
            lookup_sources = list(lookup.sources or [])
            lookup_fallback = True
        skill_hint = format_lookup_hint(lookup)
        ask_spec_locked = turn_plan_to_ask_spec(turn_plan, text)

        inj = resolve_consult_injection(
            text,
            page_data or "",
            sources=lookup_sources,
            lookup_fallback=lookup_fallback,
        )
        page_only_brief = bool(inj.get("page_only_brief"))
        inject_page = bool(inj.get("inject_page"))
        include_inventory = bool(inj.get("include_inventory"))

        scope_note = mixed_intent_scope_note(text, page_data)
        gate_note = (
            "证据闭集：只能肯定陈述本轮已注入事实链中的字段与值；"
            "没有的写「本轮证据未见」；偏好链/上轮举例禁止当成本轮表单或页面事实。"
            "禁止整段粘贴【析页结果】当作用户终答。"
        )
        scope_note = f"{scope_note} {gate_note}".strip() if scope_note else gate_note
        screen_howto = bool(turn_plan.need_screen) or is_screen_howto_question(text)
        if screen_howto:
            howto_note = (
                "本句须紧扣当前画面：控件以 DOM/page_map 为准；"
                "pageData 只补进度/*下一步 等短实况；建议动作勿只推顶栏；"
                "禁止复述【析页结果】模板。"
            )
            scope_note = f"{scope_note} {howto_note}".strip()

        if inj.get("inject_brief"):
            brief = build_platform_status_brief(
                page_context=page_context,
                page_data=page_data if inject_page else "",
                include_inventory=include_inventory,
                name_limit=0 if is_inventory_question(text) else 12,
            )
        else:
            brief = ""
    except Exception:
        logger.debug("consult_turn_plan inject failed; legacy lookup", exc_info=True)
        scope_note = (
            "证据闭集：只能肯定本轮已注入事实；没有的写「本轮证据未见」。"
            "禁止整段粘贴【析页结果】当作用户终答。"
        )
        skill_hint = ""
        inject_page = True
        try:
            from core.apps.digital_human.service.answer_chain import understand_ask
            from core.apps.digital_human.service.lookup_plan import (
                default_lookup_plan,
                format_lookup_hint,
                resolve_consult_injection,
                select_lookup_plan,
            )
            from core.apps.digital_human.service.page_guides import is_screen_howto_question
            from core.apps.digital_human.service.platform_status_brief import (
                build_platform_status_brief,
                is_inventory_question,
                mixed_intent_scope_note,
            )

            # 为什么：降级路径仍须锁定 AskSpec + 画面题短摘，避免旧路撤掉硬门槛。
            ask_spec_locked = understand_ask(text, page_data or "")
            screen_howto = bool(ask_spec_locked.need_page_facts) or is_screen_howto_question(
                text
            )
            lookup = await select_lookup_plan(
                text, page_data or "", session_id=session_id or ""
            )
            lookup_sources = list((lookup.sources if lookup else []) or [])
            lookup_fallback = bool(lookup.fallback) if lookup else True
            if not lookup_sources:
                lookup = default_lookup_plan(reason="empty_sources")
                lookup_sources = list(lookup.sources or [])
                lookup_fallback = True
            skill_hint = format_lookup_hint(lookup)
            inj = resolve_consult_injection(
                text,
                page_data or "",
                sources=lookup_sources,
                lookup_fallback=lookup_fallback,
            )
            page_only_brief = bool(inj.get("page_only_brief"))
            inject_page = bool(inj.get("inject_page"))
            include_inventory = bool(inj.get("include_inventory"))
            scope_note = mixed_intent_scope_note(text, page_data) or scope_note
            if screen_howto:
                scope_note = (
                    f"{scope_note} 本句须紧扣当前画面；禁止复述【析页结果】模板。"
                ).strip()
            if inj.get("inject_brief"):
                brief = build_platform_status_brief(
                    page_context=page_context,
                    page_data=page_data if inject_page else "",
                    include_inventory=include_inventory,
                    name_limit=0 if is_inventory_question(text) else 12,
                )
        except Exception:
            logger.debug("legacy lookup fallback failed", exc_info=True)
            screen_howto = False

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
            if isinstance(page_map, dict) and page_map:
                run_ctx["page_map"] = page_map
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
                from core.apps.digital_human.service.consultant_reload import (
                    refresh_consultant_prompt,
                )

                if agent_name == "platform_consultant":
                    refresh_consultant_prompt(agent, agent_id="platform_consultant")
            except Exception:
                logger.debug("consultant AGENT.md reload failed", exc_info=True)

            bound_model = _ensure_consultant_llm(agent, text)
            _LAST_CONSULTANT_MODEL = bound_model or ""

            # 为何：未绑定 required_skills 时 BaseAgent 会走无 Skill 直出 LLM，脑子空转。
            skill_names: List[str] = []
            if agent_name == "platform_consultant":
                skill_names = bind_consultant_required_skills(
                    agent, agent_id="platform_consultant"
                )

            # 为什么：ReAct build_context 已按 session 注入 Working；payload 只留短指代，避免双份
            dialogue = _payload_dialogue_for_session(
                session_id=session_id or "",
                tenant_id=tenant_id,
                dialogue_early=dialogue_early or "",
            )
            about = ""
            try:
                from core.apps.digital_human.service.consultant_personal import load_personal_notes

                about = load_personal_notes(tenant_id=tenant_id)
            except Exception:
                logger.debug("personal notes load failed", exc_info=True)
            # 脑子在 Agent：page/brief 已按 turn_plan.sources 注入；此处拼 page_pointer。
            # 画面题可预跑析页短摘要（非终答），降低 Observation 被整段粘贴的概率。
            page_pointer = ""
            if inject_page and (page_data or "").strip():
                raw_pd = (page_data or "").strip()
                if len(raw_pd) > 2400:
                    raw_pd = raw_pd[:2400].rstrip() + "…"
                page_pointer = (
                    "=== 本轮 page_data（实况文本；控件请调 analyze_page，词义请调 "
                    "query_platform_knowledge）===\n"
                    + raw_pd
                )
            if isinstance(page_map, dict) and page_map:
                page_pointer = (
                    (page_pointer + "\n") if page_pointer else ""
                ) + "=== 本轮 DOM 已注入 variables.page_map（调 analyze_page 时会带上）==="
            page_analysis_excerpt = ""
            if screen_howto and isinstance(page_map, dict) and page_map:
                try:
                    from core.apps.digital_human.service.analyze_page import (
                        analyze_page_map,
                        format_page_analysis_for_prompt,
                    )

                    _an = analyze_page_map(
                        page_data or "",
                        question=text,
                        page_map=page_map,
                    )
                    # 短摘：honesty+summary+建议（已降权顶栏）；禁止 Agent 原样当终答
                    raw_ex = format_page_analysis_for_prompt(_an)
                    if raw_ex:
                        page_analysis_excerpt = (
                            "=== 画面证据短摘（只作证据；禁止整段粘贴为用户终答）===\n"
                            + raw_ex
                        )
                except Exception:
                    logger.debug("page analysis excerpt failed", exc_info=True)
            if not skill_hint:
                skill_hint = (
                    "=== Agent 取证提示 ===\n"
                    "可用 Skill：analyze_page / query_platform_knowledge / answer_verify。"
                    "控件以 DOM/page_map 为准；词义走知识查询；禁止依赖已退役名词表。"
                    "作答后 answer_verify；未通过则按缺口重答。"
                    "禁止把【析页结果】整段当作 Final Answer。"
                )
            ask_block = ""
            try:
                from core.apps.digital_human.service.answer_chain import (
                    format_ask_for_prompt,
                    understand_ask,
                )

                # 优先用 turn_plan 投影的 AskSpec，避免与选源/澄清三套意图打架
                if ask_spec_locked is not None:
                    ask_block = format_ask_for_prompt(ask_spec_locked)
                else:
                    ask_block = format_ask_for_prompt(
                        understand_ask(text, page_data or "")
                    )
            except Exception:
                logger.debug("answer_chain ask_block failed", exc_info=True)

            # ContextBus slim 由 OS Envelope（sys_llm_generate）按 profile 注入；
            # 应用只传 ephemeral 事实，禁止平行组装域参考块。
            user_payload = _consultant_user_payload(
                text,
                brief,
                dialogue,
                about,
                constitution_card,
                "",
                scope_note=scope_note,
                page_analysis="\n\n".join(
                    p
                    for p in (
                        page_pointer,
                        page_analysis_excerpt,
                        skill_hint,
                        ask_block,
                    )
                    if p
                ),
                domain_context="",
            )

            ctx = AgentContext(
                session_id=session_id,
                user_id="system",
                messages=[{"role": "user", "content": user_payload}],
                skills=list(skill_names),
                variables={
                    "message": user_payload,
                    "tenant_id": tenant_id,
                    "page_data": page_data or "",
                    "page_map": page_map if isinstance(page_map, dict) else {},
                    "question": text,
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
                    # 强制核对门：首轮失败则带缺口重试一次；仍失败诚实降级
                    answer = await _enforce_answer_verify_with_retry(
                        agent=agent,
                        agent_name=agent_name,
                        question=text,
                        answer=answer,
                        page_data=page_data or "",
                        user_payload=user_payload,
                        skill_names=skill_names,
                        run_ctx=run_ctx,
                        session_id=session_id,
                        tenant_id=tenant_id,
                        brief=brief,
                        page_map=page_map,
                        ask_spec=ask_spec_locked,
                    )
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
        from core.apps.digital_human.service.consultant_knowledge import (
            ensure_generic_disclaimer,
            ensure_unreported_page_field_note,
        )

        answer = ensure_generic_disclaimer(answer, text, page_only=page_only_brief)
        answer = ensure_unreported_page_field_note(
            answer, text, page_data=page_data or ""
        )
    except Exception:
        logger.debug("consultant answer post-gates failed", exc_info=True)

    # 依据包 + 依据审计（用户可见；失败不阻断出答）
    try:
        from core.apps.digital_human.service.answer_audit import (
            answer_audit_enabled,
            build_cited_evidence,
            run_answer_audit,
            unavailable_verdict,
            verdict_to_dict,
        )

        sources = list(lookup_sources) or (["page_data", "brief"] if (page_data or brief) else [])
        _audit_q = (
            (ask_spec_locked.interpreted_ask or "").strip()
            if ask_spec_locked is not None
            else ""
        ) or text
        _focus = (
            list(ask_spec_locked.evidence_focus or [])
            if ask_spec_locked is not None
            else []
        )
        citations = build_cited_evidence(
            sources,
            question=_audit_q,
            page_data=page_data or "",
            brief=brief or "",
            constitution=constitution_card or "",
            page_map=page_map if isinstance(page_map, dict) else None,
            focus_labels=_focus or None,
        )
        if answer_audit_enabled() and (answer or "").strip():
            verdict = await run_answer_audit(
                question=_audit_q,
                answer=answer,
                citations=citations,
                page_data=page_data or "",
                brief=brief or "",
                constitution=constitution_card or "",
                page_map=page_map if isinstance(page_map, dict) else None,
                session_id=session_id or "",
            )
        else:
            verdict = unavailable_verdict(
                "审计已关闭" if not answer_audit_enabled() else "无答文可审"
            )
        # 为什么：溯源只走 AnswerAuditBadge（citations meta），禁止再脚注一行造成双「溯源：」
        answer_meta = {
            "citations": [c.to_dict() for c in citations],
            "lookup_sources": list(sources),
            "audit": verdict_to_dict(verdict),
        }
    except Exception:
        logger.debug("answer_audit path failed", exc_info=True)
        try:
            from core.apps.digital_human.service.answer_audit import unavailable_verdict

            answer_meta = {
                "citations": [],
                "lookup_sources": list(lookup_sources),
                "audit": unavailable_verdict().to_dict(),
            }
        except Exception:
            answer_meta = {}

    # G10 冻结：TTS 默认关；顾问 UI textOnly 不播音频。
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
        from core.apps.digital_human.service.operational_handoff import append_handoff_action

        answer = append_handoff_action(answer, text)
    except Exception:
        logging.getLogger(__name__).debug("operational handoff annotate failed", exc_info=True)

    try:
        from core.apps.digital_human.service.trajectory_collector import collect_turn

        collect_turn(session_id, "user", text, tenant_id=tenant_id)
        collect_turn(session_id, "assistant", answer, tenant_id=tenant_id)
    except Exception:
        logging.getLogger(__name__).debug("generate_answer trajectory failed", exc_info=True)
    try:
        from core.apps.digital_human.service.consultant_personal import remember_from_turn

        remember_from_turn(text, answer, tenant_id=tenant_id)
    except Exception:
        logging.getLogger(__name__).debug("personal remember failed", exc_info=True)

    return answer, audio, answer_meta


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
    conn_page_map: Optional[Dict[str, Any]] = None
    conn_tenant = "default"
    conn_actor = ""
    conn_scopes: list = []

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
                        from core.apps.digital_human.service.consultant_personal import (
                            sanitize_tenant_id,
                        )

                        conn_tenant = sanitize_tenant_id(msg.get("tenant_id"))
                    except Exception:
                        conn_tenant = "default"
                if msg.get("actor_id") or msg.get("user_id"):
                    conn_actor = str(msg.get("actor_id") or msg.get("user_id") or "")[:128]
                if isinstance(msg.get("scopes"), list):
                    conn_scopes = [str(s) for s in msg.get("scopes") if s]
                if isinstance(ctx_data, dict) and ctx_data.get("data"):
                    # pageData 文本实况（进度/*下一步 等）；DOM 走独立 dom 字段
                    conn_page_data = str(ctx_data["data"])[:8192]
                if isinstance(ctx_data, dict) and isinstance(ctx_data.get("dom"), dict):
                    # 为什么：禁止对 DOM 对象做字符 slice；结构裁短由前端 trimDomPageMap 完成
                    conn_page_map = dict(ctx_data["dom"])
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
                    from core.apps.digital_human.service.trajectory_collector import (
                        export_curated_sharegpt_dataset,
                        mark_feedback,
                    )

                    result = mark_feedback(conn_session, rating, correction=correction, tenant_id=conn_tenant)
                    if result.get("ok") and rating == "bad" and correction:
                        try:
                            from core.apps.digital_human.service.consultant_personal import (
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
                            from core.apps.digital_human.service.evolution_proposals import (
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
                            from core.apps.digital_human.service.consultant_sft_loop import (
                                maybe_submit_digital_human_sft,
                            )

                            sft_r = maybe_submit_digital_human_sft()
                            try:
                                from core.apps.digital_human.service.evolution_proposals import (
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
                # 与口令路径同一 dispatch：禁止直调 decide（默认 apply）绕过鉴权/decide-apply 拆分
                decision = str(msg.get("decision") or msg.get("data") or "").strip()
                proposal_id = str(msg.get("proposal_id") or "").strip()
                index_raw = msg.get("index")
                reason = str(msg.get("reason") or "").strip()
                if msg.get("actor_id") or msg.get("user_id"):
                    conn_actor = str(msg.get("actor_id") or msg.get("user_id") or "")[:128]
                if isinstance(msg.get("scopes"), list):
                    conn_scopes = [str(s) for s in msg.get("scopes") if s]
                try:
                    from core.apps.digital_human.service.consultant_command_dispatch import (
                        DispatchContext,
                        dispatch,
                    )
                    from core.apps.digital_human.service.evolution_proposals import (
                        pending_human_gate_count,
                    )

                    idx = (
                        int(index_raw)
                        if index_raw is not None and str(index_raw).strip()
                        else None
                    )
                    params: dict = {"decision": decision, "reason": reason}
                    if proposal_id:
                        params["proposal_id"] = proposal_id
                    if idx is not None:
                        params["index"] = idx
                    ctx = DispatchContext(
                        actor_id=str(conn_actor or "").strip(),
                        tenant_id=str(conn_tenant or "default"),
                        scopes=list(conn_scopes or []),
                        session_id=conn_session or "",
                        text=decision,
                        params=params,
                    )
                    # 批准且带 index：走 approve_by_index（decide→apply）；否则仅 decide
                    if decision in ("approve", "批准", "同意", "通过") and idx is not None:
                        decided = dispatch("evo.approve_by_index", ctx)
                    else:
                        decided = dispatch("evo.decide", ctx)
                        if (
                            decided.get("ok")
                            and decision in ("approve", "批准", "同意", "通过")
                            and (decided.get("proposal_id") or proposal_id)
                        ):
                            apply_ctx = DispatchContext(
                                actor_id=ctx.actor_id,
                                tenant_id=ctx.tenant_id,
                                scopes=list(ctx.scopes or []),
                                session_id=ctx.session_id,
                                text=ctx.text,
                                params={
                                    "proposal_id": decided.get("proposal_id") or proposal_id,
                                    "reason": reason or "approve",
                                },
                            )
                            applied = dispatch("evo.apply", apply_ctx)
                            decided = {
                                **decided,
                                "apply": applied,
                                "ok": bool(applied.get("ok")),
                                "result_code": applied.get("result_code")
                                if applied.get("ok")
                                else "partial",
                                "status": applied.get("status") or decided.get("status"),
                                "reply": applied.get("reply") or decided.get("reply"),
                            }
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "evolution_decide_ack",
                                "ok": bool(decided.get("ok")),
                                "pending": pending_human_gate_count(),
                                "result_code": decided.get("result_code"),
                                "reply": decided.get("reply"),
                                "proposal_id": decided.get("proposal_id"),
                                "status": decided.get("status"),
                                "e5_claimed": False,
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
                    from core.apps.digital_human.service.evolution_proposals import (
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
                # 与口令「扫描领域进化」同一 dispatch，禁止无鉴权直调 bridge
                if msg.get("actor_id") or msg.get("user_id"):
                    conn_actor = str(msg.get("actor_id") or msg.get("user_id") or "")[:128]
                if isinstance(msg.get("scopes"), list):
                    conn_scopes = [str(s) for s in msg.get("scopes") if s]
                try:
                    from core.apps.digital_human.service.consultant_command_dispatch import (
                        DispatchContext,
                        dispatch,
                    )
                    from core.apps.digital_human.service.evolution_proposals import (
                        list_evolution_proposals,
                        pending_human_gate_count,
                        slim_evolution_proposal_for_ui,
                    )

                    out = dispatch(
                        "evo.domain_scan",
                        DispatchContext(
                            actor_id=str(conn_actor or "").strip(),
                            tenant_id=str(conn_tenant or "default"),
                            scopes=list(conn_scopes or []),
                            session_id=conn_session or "",
                            text="扫描领域进化",
                        ),
                    )
                    pending = (
                        list_evolution_proposals(status="HUMAN_GATE", limit=20)
                        if out.get("ok")
                        else []
                    )
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "evolution_scan_ack",
                                "ok": bool(out.get("ok")),
                                "result_code": out.get("result_code"),
                                "reply": out.get("reply"),
                                "created": (out.get("scan") or {}).get("created") or [],
                                "skipped": (out.get("scan") or {}).get("skipped") or [],
                                "pending": pending_human_gate_count() if out.get("ok") else 0,
                                "e5_claimed": False,
                                "production_write": False,
                                "production_model_changed": False,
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
                        from core.apps.digital_human.service.consultant_personal import (
                            sanitize_tenant_id,
                        )

                        conn_tenant = sanitize_tenant_id(msg.get("tenant_id"))
                    except Exception:
                        conn_tenant = "default"
                if msg.get("actor_id") or msg.get("user_id"):
                    conn_actor = str(msg.get("actor_id") or msg.get("user_id") or "")[:128]
                if isinstance(msg.get("scopes"), list):
                    conn_scopes = [str(s) for s in msg.get("scopes") if s]

                try:
                    await websocket.send_text(json.dumps(_consultant_status_frame(user_text)))
                except Exception:  # noqa: cleanup-best-effort
                    pass

                answer, audio, ans_meta = await generate_answer(
                    user_text,
                    page_context,
                    session_id=conn_session,
                    page_data=conn_page_data,
                    tenant_id=conn_tenant,
                    actor_id=conn_actor,
                    scopes=conn_scopes,
                    page_map=conn_page_map,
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
                if isinstance(ans_meta, dict) and ans_meta:
                    if ans_meta.get("audit") is not None:
                        resp["audit"] = ans_meta.get("audit")
                    if ans_meta.get("citations") is not None:
                        resp["citations"] = ans_meta.get("citations")
                    if ans_meta.get("lookup_sources") is not None:
                        resp["lookup_sources"] = ans_meta.get("lookup_sources")
                    if ans_meta.get("clarify_options") is not None:
                        resp["clarify_options"] = ans_meta.get("clarify_options")
                    if ans_meta.get("clarify") is not None:
                        resp["clarify"] = ans_meta.get("clarify")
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
                        answer, audio, ans_meta = await generate_answer(
                            text,
                            page_context,
                            session_id=conn_session,
                            page_data=conn_page_data,
                            tenant_id=conn_tenant,
                            actor_id=conn_actor,
                            scopes=conn_scopes,
                            page_map=conn_page_map,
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
                        if isinstance(ans_meta, dict) and ans_meta:
                            if ans_meta.get("audit") is not None:
                                resp["audit"] = ans_meta.get("audit")
                            if ans_meta.get("citations") is not None:
                                resp["citations"] = ans_meta.get("citations")
                            if ans_meta.get("lookup_sources") is not None:
                                resp["lookup_sources"] = ans_meta.get("lookup_sources")
                            if ans_meta.get("clarify_options") is not None:
                                resp["clarify_options"] = ans_meta.get("clarify_options")
                            if ans_meta.get("clarify") is not None:
                                resp["clarify"] = ans_meta.get("clarify")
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
            from core.apps.digital_human.service.trajectory_collector import (
                export_curated_sharegpt_dataset,
                export_seed_sharegpt_dataset,
            )

            export_curated_sharegpt_dataset(session_filter=conn_session)
            export_seed_sharegpt_dataset()
            try:
                from core.apps.digital_human.service.consultant_sft_loop import (
                    maybe_submit_digital_human_sft,
                )

                maybe_submit_digital_human_sft()
            except Exception:
                logging.getLogger(__name__).debug(
                    "auto sft on session end failed", exc_info=True
                )
        except Exception:
            logging.getLogger(__name__).debug('trajectory export failed', exc_info=True)
