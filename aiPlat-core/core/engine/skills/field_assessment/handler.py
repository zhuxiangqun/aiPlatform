"""
Field Assessment Handler — ontology 五步推理；路径未命中则输入约束 LLM 出报告。

诚实约束：报告痛点列须落在客户输入闭集；禁止痛点启发表；LLM 失败则只列客户输入。
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List

from core.harness.infrastructure.gateway.fde_notifier import _notify_safe

logger = logging.getLogger("field_assessment")

_FALLBACK_FORMAT = """\
你是 FDE 现场诊断助手。本体推理路径未命中，只能基于下方「客户输入」写诊断报告。

强制：
- 只使用客户输入闭集中出现的痛点/字段；禁止编造未提供的痛点行。
- 禁止引入客户输入未出现的成套业务场景模板。
- 机会与切入必须从该条痛点语义归纳，并标注（待确认）若证据不足。
- 规则评分一节写 ontology_path_miss。
- 禁止输出「步骤1/2/3」「分析过程」「可能方案角度」等推理草稿；第一个字符起必须是下方「## 第一层」标题。

必须输出以下标题结构（可增补表格列，勿改大标题层级）：

## 第一层：确定性分析（仅基于已提供的输入）

### 1. 痛点 → AI 增强机会映射
表格列：# | 客户痛点（📋 客户输入） | AI 增强机会 | 推荐切入

### 2. 客户画像摘要
公司/行业/技术栈/POC/推荐本体域

### 3. 深层问题

## 第二层：本体与规则评分

### 4. 规则命中 / 缺口

### 5. 推理摘要

## 第三层：落地建议

### 6. Top 3 落地机会

### 7. POC 路线图（建议 2–4 周）

### 8. 待确认问题清单
"""


async def execute(params: Dict[str, Any]) -> Dict[str, Any]:
    """Main handler: ontology 五步；fallback 时输入约束 LLM。

    Args:
        params: Skill 入参（domain_id / customer_profile / pain_points 等）。
        可含 ``llm_generate``（测试注入，async (messages)->dict|str）。
    """
    domain_id = str(params.get("domain_id") or "").strip()
    session_id = str(params.get("session_id") or "").strip()
    profile = params.get("customer_profile") if isinstance(params.get("customer_profile"), dict) else {}
    llm_generate = params.get("llm_generate")

    company = str(params.get("company_name") or profile.get("company_name") or "").strip()
    industry = str(params.get("industry") or profile.get("industry") or "").strip()
    pain_raw = params.get("pain_points") or profile.get("pain_points") or ""
    if isinstance(pain_raw, list):
        pain_points = "；".join(str(x).strip() for x in pain_raw if str(x).strip())
    else:
        pain_points = str(pain_raw).strip()
    tech = (
        params.get("existing_tech_stack")
        or profile.get("existing_tech_stack")
        or params.get("tech_stack")
        or profile.get("tech_stack")
        or []
    )
    tech_s = _normalize_tech_stack(tech)
    poc = str(
        params.get("poc_timeline")
        or params.get("timeline")
        or profile.get("poc_timeline")
        or ""
    ).strip()

    if not session_id:
        import time as _time_sid
        import uuid as _uuid_sid

        slug = company or "diag"
        session_id = f"session_{slug}_{int(_time_sid.time())}_{_uuid_sid.uuid4().hex[:6]}"

    task_parts: List[str] = []
    if company:
        task_parts.append(f"客户 {company}")
    if industry:
        task_parts.append(f"{industry}行业")
    if pain_points:
        task_parts.append(f"痛点: {pain_points}")
    if poc:
        task_parts.append(f"目标: {poc}")
    task = " ".join(task_parts) if task_parts else f"分析 domain={domain_id or 'unknown'} 的业务问题"

    reasoning_result: Dict[str, Any] = {}
    try:
        from core.harness.syscalls.ontology_reason import sys_ontology_reason

        reasoning_result = await sys_ontology_reason(
            task=task,
            domain_id=domain_id or None,
        )
        logger.info(
            "OntologyAgent completed: mode=%s, path=%s",
            reasoning_result.get("mode", "?"),
            reasoning_result.get("selected_path", "?"),
        )
    except Exception as e:
        logger.warning("OntologyAgent reasoning failed: %s", e)
        reasoning_result = {"error": str(e), "mode": "react_fallback", "nl_output": ""}

    scoring_results = reasoning_result.get("scoring_results", []) or []
    path_result = reasoning_result.get("path_result", {}) or {}
    reasoning_trace = reasoning_result.get("reasoning_trace", []) or []
    nl = str(reasoning_result.get("nl_output") or "").strip()
    mode = str(reasoning_result.get("mode") or "unknown")
    path_fallback = mode == "react_fallback" or _is_path_miss_nl(nl)

    diagnosis = {
        "domain_id": domain_id,
        "session_id": session_id,
        "company_name": company,
        "industry": industry,
        "mode": mode,
        "selected_path": reasoning_result.get("selected_path", ""),
        "nl_summary": nl,
        "issues_found": len(scoring_results) if isinstance(scoring_results, list) else 0,
        "high_priority_issues": len(
            [
                r
                for r in (scoring_results if isinstance(scoring_results, list) else [])
                if isinstance(r, dict) and r.get("level") == "high"
            ]
        ),
        "terminal_entities": (
            path_result.get("terminal_entities", [])
            if isinstance(path_result, dict)
            else []
        ),
        "recommended_domain": domain_id or "待确认",
        "deep_problem": _deep_problem_from(
            pain_points, nl, domain_id=domain_id, mode=mode
        ),
    }

    quality = {
        "reasoning_trace_complete": len(reasoning_trace) >= 3,
        "scoring_applied": isinstance(scoring_results, list) and len(scoring_results) > 0,
        "path_completed": (
            bool(path_result.get("completed")) if isinstance(path_result, dict) else False
        ),
        "confidence": _estimate_confidence(reasoning_result),
        "path_fallback": path_fallback,
    }

    if path_fallback:
        markdown = await _llm_fallback_markdown(
            company=company,
            industry=industry,
            pain_points=pain_points,
            tech_s=tech_s,
            poc=poc,
            domain_id=domain_id,
            diagnosis=diagnosis,
            quality=quality,
            llm_generate=llm_generate,
        )
    else:
        markdown = _build_markdown_from_reasoning(
            company=company,
            industry=industry,
            pain_points=pain_points,
            tech_s=tech_s,
            poc=poc,
            domain_id=domain_id,
            diagnosis=diagnosis,
            scoring_results=scoring_results if isinstance(scoring_results, list) else [],
            nl=nl,
            quality=quality,
        )

    _notify_safe(
        "诊断报告生成",
        domain_id or company or "fde",
        {"issues_found": diagnosis.get("issues_found", 0)},
    )

    return {
        "markdown": markdown,
        "diagnosis": diagnosis,
        "reasoning_trace": reasoning_trace,
        "quality_indicators": quality,
        "text": markdown,
        "output": markdown,
        "session_id": session_id,
    }


def _is_path_miss_nl(nl: str) -> bool:
    """本体未命中路径时的降级文案检测。

    Args:
        nl: nl_output 文本。
    """
    s = (nl or "").strip()
    return ("未在域" in s and "找到匹配推理路径" in s) or "No reasoning path found" in s


def split_pain_points(pain_points: str) -> List[str]:
    """将客户痛点拆成表格行（只保留输入里有的条目，不发明痛点）。

    Args:
        pain_points: 原始痛点文本或「；」分隔列表。

    Returns:
        去空后的痛点列表（最多 8 条）。
    """
    raw = (pain_points or "").strip()
    if not raw:
        return []
    parts = re.split(r"[；;\n]+", raw)
    out: List[str] = []
    for p in parts:
        s = re.sub(r"^[\d]+[\.、)）]\s*", "", (p or "").strip())
        if s:
            out.append(s)
    return out[:8]


def _deep_problem_from(
    pain_points: str,
    nl: str,
    *,
    domain_id: str = "",
    mode: str = "",
) -> str:
    """深层问题：优先本体 NL；路径未命中则归纳客户输入首条痛点。

    Args:
        pain_points: 客户痛点。
        nl: 本体 nl_output。
        domain_id: 推荐域。
        mode: 推理模式。
    """
    if nl and not _is_path_miss_nl(nl):
        first = nl.split("\n", 1)[0].strip()
        if first and "Try a different question" not in first:
            return first[:200]
    pains = split_pain_points(pain_points)
    if pains:
        head = pains[0][:100]
        dom = domain_id or "未指定"
        if mode == "react_fallback" or _is_path_miss_nl(nl):
            return (
                f"域「{dom}」未命中推理路径；基于客户输入，核心缺口围绕：{head}"
            )[:200]
        return f"客户输入核心痛点：{head}"[:200]
    return "客户业务痛点与本体能力尚未对齐（待确认）"


def _normalize_tech_stack(tech: Any) -> str:
    """将 existing_tech_stack 规范为顿号连接串。

    Args:
        tech: 列表、逗号/顿号分隔字符串，或其它可 str 值。
    """
    if isinstance(tech, list):
        parts = [str(x).strip() for x in tech if str(x).strip()]
    else:
        raw = str(tech or "").strip()
        if not raw:
            return ""
        parts = [p.strip() for p in re.split(r"[,，、;/｜|]+", raw) if p.strip()]
    return "、".join(parts)


def _profile_summary_bullets(
    *,
    company: str,
    industry: str,
    tech_s: str,
    poc: str,
    domain_id: str,
) -> str:
    """客户画像摘要确定性 bullet（闭集，不经 LLM）。

    Args:
        company: 公司。
        industry: 行业。
        tech_s: 技术栈。
        poc: POC。
        domain_id: 域。
    """
    return (
        f"- 公司：{company or '（未提供，待确认）'}\n"
        f"- 行业：{industry or '（未提供，待确认）'}\n"
        f"- 现有技术栈：{tech_s or '（未提供，待确认）'}\n"
        f"- POC 目标：{poc or '（待确认）'}\n"
        f"- 推荐本体域：{domain_id or '待确认'}"
    )


def _ground_customer_profile_section(
    md: str,
    *,
    company: str,
    industry: str,
    tech_s: str,
    poc: str,
    domain_id: str,
) -> str:
    """用闭集输入覆盖报告中的「客户画像摘要」，防止 LLM 写成未提供。

    Args:
        md: LLM 报告 markdown。
        company: 公司。
        industry: 行业。
        tech_s: 技术栈。
        poc: POC。
        domain_id: 域。
    """
    bullets = _profile_summary_bullets(
        company=company,
        industry=industry,
        tech_s=tech_s,
        poc=poc,
        domain_id=domain_id,
    )
    body = (
        "### 2. 客户画像摘要\n"
        "[](to_fde)\n"
        f"{bullets}\n"
    )
    # 不用 re.M：否则 $ 会在每行末提前截断，旧「未提供」行残留
    pat = re.compile(
        r"###\s*2\.\s*客户画像摘要[^\n]*\n(?:\[\]\([^)]+\)\n)?([\s\S]*?)(?=\n###|\n## |\Z)",
    )
    if pat.search(md or ""):
        return pat.sub(body.rstrip("\n") + "\n", md, count=1)
    # 无该节时插到第一层痛点表之后 / 深层问题之前
    insert_at = re.search(r"\n###\s*3\.\s*深层问题", md or "")
    if insert_at:
        i = insert_at.start()
        return (md[:i] + "\n\n" + body + md[i:]).strip()
    return ((md or "").rstrip() + "\n\n" + body).strip()


def _profile_block(
    *,
    company: str,
    industry: str,
    pain_points: str,
    tech_s: str,
    poc: str,
    domain_id: str,
) -> str:
    """拼给 LLM 的客户输入闭集。"""
    pains = split_pain_points(pain_points)
    pain_lines = "\n".join(f"- {p}" for p in pains) if pains else "- （未提供）"
    return (
        f"公司: {company or '（未提供）'}\n"
        f"行业: {industry or '（未提供）'}\n"
        f"现有技术栈: {tech_s or '（未提供）'}\n"
        f"POC/时间线: {poc or '（未提供）'}\n"
        f"推荐本体域: {domain_id or '（未提供）'}\n"
        f"痛点列表（仅这些行可写入报告）:\n{pain_lines}\n"
    )


async def _llm_fallback_markdown(
    *,
    company: str,
    industry: str,
    pain_points: str,
    tech_s: str,
    poc: str,
    domain_id: str,
    diagnosis: Dict[str, Any],
    quality: Dict[str, Any],
    llm_generate: Any = None,
) -> str:
    """路径未命中：输入约束 LLM；失败则诚实极简报告。

    Args:
        company: 公司。
        industry: 行业。
        pain_points: 痛点。
        tech_s: 技术栈。
        poc: POC。
        domain_id: 域。
        diagnosis: 诊断结构。
        quality: 质量指示。
        llm_generate: 可选注入；签名 ``async (messages) -> dict|str``。
    """
    user = (
        "=== 客户输入（闭集）===\n"
        + _profile_block(
            company=company,
            industry=industry,
            pain_points=pain_points,
            tech_s=tech_s,
            poc=poc,
            domain_id=domain_id,
        )
        + f"\n深层问题草稿: {diagnosis.get('deep_problem') or '待确认'}\n"
        f"置信度草稿: {quality.get('confidence', 0.4)}\n"
    )
    messages = [
        {"role": "system", "content": _FALLBACK_FORMAT},
        {"role": "user", "content": user},
    ]
    try:
        content = await _call_fallback_llm(messages, llm_generate=llm_generate)
        md = _extract_markdown(content)
        if md and "痛点" in md:
            if _report_invents_pain_rows(md, pain_points):
                logger.warning(
                    "fallback LLM invented pain rows outside customer input; using honest stub"
                )
            else:
                # 为什么：画像字段必须来自客户输入闭集，不信任 LLM 写「未提供」
                return _ground_customer_profile_section(
                    md,
                    company=company,
                    industry=industry,
                    tech_s=tech_s,
                    poc=poc,
                    domain_id=domain_id,
                )
    except Exception:
        logger.warning("fallback LLM diagnosis failed", exc_info=True)
    return _honest_stub_markdown(
        company=company,
        industry=industry,
        pain_points=pain_points,
        tech_s=tech_s,
        poc=poc,
        domain_id=domain_id,
        diagnosis=diagnosis,
        quality=quality,
    )


async def _call_fallback_llm(
    messages: List[Dict[str, str]],
    *,
    llm_generate: Any = None,
) -> str:
    """调用 clarify 模生成报告正文。

    Args:
        messages: chat messages。
        llm_generate: 测试注入。
    """
    if llm_generate is not None:
        result = await llm_generate(messages)
    else:
        from core.api.core_facade import best_model_for_purpose, sys_llm_generate

        model_name = best_model_for_purpose("clarify")
        # 为什么：评估报告一次性生成，禁会话 Memory/ContextBus（minimal-ok: field_assessment）
        result = await sys_llm_generate(
            None,
            messages,
            model_name=model_name,
            temperature=0.2,
            max_tokens=2200,
            purpose="clarify",
            gate_mode="minimal",  # minimal-ok: envelope
            trace_context={"skip_claude_md": True, "purpose": "clarify"},
        )
    if isinstance(result, dict):
        return str(result.get("content") or "").strip()
    return str(getattr(result, "content", "") or result or "").strip()


def _extract_markdown(content: str) -> str:
    """从模型输出抽出正式报告（从「## 第一层」起，丢掉步骤/推理草稿）。

    Args:
        content: LLM 原文。
    """
    raw = (content or "").strip()
    if not raw:
        return ""
    if "```" in raw:
        m = re.search(r"```(?:markdown|md)?\s*([\s\S]*?)```", raw, re.I)
        if m:
            raw = m.group(1).strip()
    # 优先锚定正式报告标题，避免「步骤1…」草稿进交付面
    for marker in ("## 第一层", "## 第一层：", "## 第一层:"):
        idx = raw.find(marker)
        if idx >= 0:
            return raw[idx:].strip()
    idx = raw.find("## ")
    if idx >= 0:
        raw = raw[idx:]
    return raw.strip()


def _extract_mapped_pain_cells(md: str) -> List[str]:
    """从「痛点 → AI 增强机会映射」小节表格抽出客户痛点列（闭集核对用）。

    Args:
        md: 报告 markdown。
    """
    out: List[str] = []
    in_section = False
    for line in (md or "").splitlines():
        s = line.strip()
        if s.startswith("###"):
            in_section = "痛点" in s and ("机会" in s or "映射" in s)
            continue
        if s.startswith("## ") and not s.startswith("###"):
            in_section = False
            continue
        if not in_section or not s.startswith("|"):
            continue
        parts = [p.strip() for p in s.strip("|").split("|")]
        if len(parts) < 3:
            continue
        if parts[0] in ("#",) or set(parts[0]) <= set("-: "):
            continue
        if "客户痛点" in parts[1] or parts[1] in ("痛点",):
            continue
        if parts[0].isdigit() or re.match(r"^\d+[\.、]?$", parts[0]):
            pain = parts[1]
        else:
            pain = parts[0]
        if pain and "---" not in pain:
            out.append(pain)
    return out


def _pain_grounded(customer_pains: List[str], report_pain: str) -> bool:
    """报告痛点是否被某条客户输入覆盖（子串双向）。

    Args:
        customer_pains: 客户痛点列表。
        report_pain: 报告中的痛点单元格。
    """
    r = (report_pain or "").strip()
    if not r or r.startswith("（"):
        return True
    for c in customer_pains:
        c = (c or "").strip()
        if not c:
            continue
        if r in c or c in r:
            return True
    return False


def _report_invents_pain_rows(md: str, pain_points: str) -> bool:
    """报告痛点列出现客户输入闭集之外的实质行 → 串域/编造。

    Args:
        md: 模型 markdown。
        pain_points: 客户痛点原文。
    """
    customer = split_pain_points(pain_points)
    mapped = _extract_mapped_pain_cells(md)
    # 为什么：客户痛点为空时，映射表仍有实质行 = 闭集外编造，禁止当「已接地」成功
    if not customer:
        return bool(mapped)
    for rp in mapped:
        if not _pain_grounded(customer, rp):
            return True
    return False


def _honest_stub_markdown(
    *,
    company: str,
    industry: str,
    pain_points: str,
    tech_s: str,
    poc: str,
    domain_id: str,
    diagnosis: Dict[str, Any],
    quality: Dict[str, Any],
) -> str:
    """LLM 失败时的诚实极简报告：只列客户痛点，机会标待确认。

    Args:
        company: 公司。
        industry: 行业。
        pain_points: 痛点。
        tech_s: 技术栈。
        poc: POC。
        domain_id: 域。
        diagnosis: 诊断。
        quality: 质量。
    """
    company_l = company or "（未提供，待确认）"
    industry_l = industry or "（未提供，待确认）"
    domain_l = domain_id or "待确认"
    deep = diagnosis.get("deep_problem") or "待确认"
    conf = quality.get("confidence", 0.4)
    pains = split_pain_points(pain_points) or ["（未提供痛点，待确认）"]
    map_rows = [
        f"| {i} | {p} | （待从痛点归纳，LLM 未返回） | （待确认） |"
        for i, p in enumerate(pains, 1)
    ]
    top_lines = [
        f"{i}. **（待确认）** — 对应痛点：{(p if len(p) <= 40 else p[:40] + '…')}"
        for i, p in enumerate(pains[:3], 1)
    ]
    return f"""## 第一层：确定性分析（仅基于已提供的输入）

### 1. 痛点 → AI 增强机会映射
[](to_client)
| # | 客户痛点（📋 客户输入） | AI 增强机会 | 推荐切入 |
|---|------------------------|------------|---------|
{chr(10).join(map_rows)}

### 2. 客户画像摘要
[](to_fde)
- 公司：{company_l}
- 行业：{industry_l}
- 现有技术栈：{tech_s or '（未提供，待确认）'}
- POC 目标：{poc or '（待确认）'}
- 推荐本体域：{domain_l}

### 3. 深层问题
[](to_client)
**深层问题：{deep}**

根因判断：域「{domain_l}」推理路径未命中；当前仅列出客户输入痛点，机会待补齐本体路径或重跑生成（待确认）。
推荐本体域：{domain_l}

## 第二层：本体与规则评分

### 4. 规则命中 / 缺口
| # | 规则/缺口 | 级别 | 说明 |
|---|----------|------|------|
| 1 | ontology_path_miss | high | 未在域「{domain_l}」命中推理路径，规则评分未执行（待补路径/对齐本体） |

置信度：{conf}

### 5. 推理摘要
未在域「{domain_l}」找到匹配推理路径，已降级为基于客户输入的诊断建议。

## 第三层：落地建议

### 6. Top 3 落地机会
{chr(10).join(top_lines)}

### 7. POC 路线图（建议 2–4 周）
1. 周1：确认域「{domain_l}」与痛点对齐；补推理路径
2. 周2：按首条痛点做最小可验证闭环（待确认）
3. 周3：与现有技术栈（{tech_s or '待确认'}）双轨验证
4. 周4：验收（对照首条痛点是否可度量改善）

### 8. 待确认问题清单
- 痛点优先级是否与表单一致（待确认）
- 现有系统与数据驻留要求（待确认）
- 域「{domain_l}」推理路径补齐计划（待确认）
"""


def _build_markdown_from_reasoning(
    *,
    company: str,
    industry: str,
    pain_points: str,
    tech_s: str,
    poc: str,
    domain_id: str,
    diagnosis: Dict[str, Any],
    scoring_results: List[Any],
    nl: str,
    quality: Dict[str, Any],
) -> str:
    """路径命中时：用客户痛点 + 推理 NL/评分拼报告（无痛点启发表）。

    Args:
        company: 公司。
        industry: 行业。
        pain_points: 痛点。
        tech_s: 技术栈。
        poc: POC。
        domain_id: 域。
        diagnosis: 诊断。
        scoring_results: 评分。
        nl: 推理摘要。
        quality: 质量。
    """
    company_l = company or "（未提供，待确认）"
    industry_l = industry or "（未提供，待确认）"
    domain_l = domain_id or "待确认"
    deep = diagnosis.get("deep_problem") or "待确认"
    conf = quality.get("confidence", 0.5)
    pains = split_pain_points(pain_points) or ["（未提供痛点，待确认）"]
    map_rows = [
        f"| {i} | {p} | 见推理摘要（待与客户确认） | "
        f"{'POC（待确认）' if i == 1 else '二期（待确认）'} |"
        for i, p in enumerate(pains, 1)
    ]
    issues_lines: List[str] = []
    for i, r in enumerate(scoring_results[:8], 1):
        if isinstance(r, dict):
            issues_lines.append(
                f"| {i} | {r.get('rule_id') or r.get('name') or 'issue'} | "
                f"{r.get('level') or 'medium'} | {r.get('message') or r.get('reason') or ''} |"
            )
        else:
            issues_lines.append(f"| {i} | — | — | {r} |")
    if not issues_lines:
        issues_lines.append("| 1 | scoring_empty | medium | 本轮无规则命中明细（待确认） |")
    nl_block = nl if nl else f"建议以「{poc or '待确认'}」为优先切口（待确认）。"
    top_lines = [
        f"{i}. **见推理摘要** — 对应痛点：{(p if len(p) <= 40 else p[:40] + '…')}"
        for i, p in enumerate(pains[:3], 1)
    ]
    return f"""## 第一层：确定性分析（仅基于已提供的输入）

### 1. 痛点 → AI 增强机会映射
[](to_client)
| # | 客户痛点（📋 客户输入） | AI 增强机会 | 推荐切入 |
|---|------------------------|------------|---------|
{chr(10).join(map_rows)}

### 2. 客户画像摘要
[](to_fde)
- 公司：{company_l}
- 行业：{industry_l}
- 现有技术栈：{tech_s or '（未提供，待确认）'}
- POC 目标：{poc or '（待确认）'}
- 推荐本体域：{domain_l}

### 3. 深层问题
[](to_client)
**深层问题：{deep}**

根因判断：表层诉求需落到可执行语义模型与可验证闭环（待与客户确认）。
推荐本体域：{domain_l}

## 第二层：本体与规则评分

### 4. 规则命中 / 缺口
| # | 规则/缺口 | 级别 | 说明 |
|---|----------|------|------|
{chr(10).join(issues_lines)}

置信度：{conf}

### 5. 推理摘要
{nl_block}

## 第三层：落地建议

### 6. Top 3 落地机会
{chr(10).join(top_lines)}

### 7. POC 路线图（建议 2–4 周）
1. 周1：确认域「{domain_l}」与痛点对齐
2. 周2：按 Top1 机会做最小可验证闭环
3. 周3：与现有技术栈（{tech_s or '待确认'}）双轨验证
4. 周4：验收（对照首条痛点是否可度量改善）

### 8. 待确认问题清单
- 痛点优先级是否与表单一致（待确认）
- 现有系统与数据驻留要求（待确认）
- 域「{domain_l}」后续演进（待确认）
"""


def _estimate_confidence(result: Dict) -> float:
    """Estimate confidence from reasoning trace completeness.

    Args:
        result: ontology_reason 结果 dict。
    """
    if str(result.get("mode") or "") == "react_fallback":
        return 0.4
    trace = result.get("reasoning_trace", [])
    if not trace:
        return 0.45
    successful = sum(1 for t in trace if isinstance(t, dict) and t.get("success", True))
    return round(min(0.95, successful / max(len(trace), 1)), 2)


# 兼容旧测试名：诚实 stub 即无词表路径
def _build_markdown(**kwargs: Any) -> str:
    """兼容旧调用：委托诚实 stub（无启发表）。"""
    return _honest_stub_markdown(
        company=str(kwargs.get("company") or ""),
        industry=str(kwargs.get("industry") or ""),
        pain_points=str(kwargs.get("pain_points") or ""),
        tech_s=str(kwargs.get("tech_s") or ""),
        poc=str(kwargs.get("poc") or ""),
        domain_id=str(kwargs.get("domain_id") or ""),
        diagnosis=kwargs.get("diagnosis") if isinstance(kwargs.get("diagnosis"), dict) else {},
        quality=kwargs.get("quality") if isinstance(kwargs.get("quality"), dict) else {},
    )
