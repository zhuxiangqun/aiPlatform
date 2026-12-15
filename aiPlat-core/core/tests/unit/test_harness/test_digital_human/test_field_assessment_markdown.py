"""field_assessment：fallback 用输入约束 LLM；禁止串域工单模板与痛点启发表。"""
from __future__ import annotations

import pytest

from core.engine.skills.field_assessment.handler import (
    _extract_markdown,
    _ground_customer_profile_section,
    _honest_stub_markdown,
    _normalize_tech_stack,
    _report_invents_pain_rows,
    execute,
    split_pain_points,
)


def test_split_pain_points_keeps_customer_clauses():
    raw = (
        "现有选拔方式效度缺乏实证，效标验证能力缺失；"
        "评分口径与历史数据留在厂商侧，资产不归客户；"
        "催单靠人工追"
    )
    parts = split_pain_points(raw)
    assert len(parts) == 3
    assert "效标" in parts[0]
    assert "厂商" in parts[1]
    assert "催单" in parts[2]


def test_honest_stub_lists_input_pains_no_workorder_template():
    pain = (
        "选人标准不显性、评分基准不统一、判断证据不可追溯；"
        "HR单岗位从需求到首份报告周期长，效率待提升"
    )
    md = _honest_stub_markdown(
        company="MTW-syu",
        industry="其他",
        pain_points=pain,
        tech_s="本地语音模型、私有化部署",
        poc="一期试点",
        domain_id="ai-interview",
        diagnosis={"deep_problem": "域未命中；核心缺口围绕选人标准"},
        quality={"confidence": 0.4, "path_fallback": True},
    )
    assert "MTW-syu" in md
    assert "选人标准" in md
    assert "ontology_path_miss" in md
    assert "师傅到场签到" not in md
    assert "安装/维修记录散落" not in md
    assert "微信群派单" not in md


def test_extract_markdown_strips_analysis_preamble():
    raw = """# 步骤1：分析
- 闭集约束
### 步骤4：选择
最终如下。

## 第一层：确定性分析（仅基于已提供的输入）

### 1. 痛点 → AI 增强机会映射
| 1 | 选人 | A | POC |
"""
    out = _extract_markdown(raw)
    assert out.startswith("## 第一层")
    assert "步骤1" not in out


def test_normalize_tech_stack_joins_list_and_splitters():
    assert _normalize_tech_stack(["本地语音模型", "私有化部署"]) == "本地语音模型、私有化部署"
    assert _normalize_tech_stack("Python, PostgreSQL、NATS") == "Python、PostgreSQL、NATS"


def test_ground_profile_overwrites_llm_missing_tech():
    md = """## 第一层
### 2. 客户画像摘要
- 公司：MTW-syu
- 现有技术栈：未提供

### 3. 深层问题
x
"""
    out = _ground_customer_profile_section(
        md,
        company="MTW-syu",
        industry="其他",
        tech_s="本地语音模型、私有化部署",
        poc="一期试点",
        domain_id="ai-interview",
    )
    assert "本地语音模型、私有化部署" in out
    assert "现有技术栈：未提供" not in out
    assert "一期试点" in out


def test_invented_pain_rows_detector():
    md_bad = """### 1. 痛点 → AI 增强机会映射
| # | 客户痛点（📋 客户输入） | AI 增强机会 | 推荐切入 |
| 1 | 选人标准不显性 | A | POC |
| 2 | 安装/维修记录散落 | B | 二期 |
"""
    assert _report_invents_pain_rows(md_bad, "选人标准不显性")
    md_ok = """### 1. 痛点 → AI 增强机会映射
| # | 客户痛点（📋 客户输入） | AI 增强机会 | 推荐切入 |
| 1 | 选人标准不显性 | A | POC |
"""
    assert not _report_invents_pain_rows(md_ok, "选人标准不显性")


def test_empty_customer_pains_with_mapped_rows_is_invention():
    md = """### 1. 痛点 → AI 增强机会映射
| # | 客户痛点（📋 客户输入） | AI 增强机会 | 推荐切入 |
| 1 | 安装/维修记录散落 | B | 二期 |
"""
    assert _report_invents_pain_rows(md, "")
    assert _report_invents_pain_rows(md, "   ")


@pytest.mark.asyncio
async def test_execute_fallback_uses_injected_llm(monkeypatch):
    async def _fake_reason(**_kwargs):
        return {
            "mode": "react_fallback",
            "nl_output": "未在域「ai-interview」找到匹配推理路径，已降级为基于客户输入的诊断建议。",
            "scoring_results": [],
            "path_result": {},
            "reasoning_trace": [],
        }

    monkeypatch.setattr(
        "core.harness.syscalls.ontology_reason.sys_ontology_reason",
        _fake_reason,
    )

    async def _fake_llm(_messages):
        return {
            "content": """## 第一层：确定性分析（仅基于已提供的输入）

### 1. 痛点 → AI 增强机会映射
| # | 客户痛点（📋 客户输入） | AI 增强机会 | 推荐切入 |
| 1 | 选人标准不显性 | 标准显性化与证据链 | POC（待确认） |

### 2. 客户画像摘要
- 公司：MTW-syu
- 现有技术栈：未提供

### 3. 深层问题
选人标准

## 第二层：本体与规则评分

### 4. 规则命中 / 缺口
| 1 | ontology_path_miss | high | miss |

### 5. 推理摘要
path miss

## 第三层：落地建议

### 6. Top 3 落地机会
1. 标准显性化

### 7. POC 路线图（建议 2–4 周）
1. 周1

### 8. 风险与待确认
- 待确认
"""
        }

    out = await execute(
        {
            "company_name": "MTW-syu",
            "industry": "其他",
            "pain_points": "选人标准不显性、评分基准不统一",
            "existing_tech_stack": ["本地语音模型"],
            "domain_id": "ai-interview",
            "llm_generate": _fake_llm,
        }
    )
    md = out["markdown"]
    assert "选人标准" in md
    assert "标准显性化" in md
    assert "本地语音模型" in md
    assert "现有技术栈：未提供" not in md
    assert "师傅到场" not in md


@pytest.mark.asyncio
async def test_execute_fallback_rejects_invented_pain_llm(monkeypatch):
    async def _fake_reason(**_kwargs):
        return {
            "mode": "react_fallback",
            "nl_output": "未在域「ai-interview」找到匹配推理路径，已降级。",
            "scoring_results": [],
            "path_result": {},
            "reasoning_trace": [],
        }

    monkeypatch.setattr(
        "core.harness.syscalls.ontology_reason.sys_ontology_reason",
        _fake_reason,
    )

    async def _bad_llm(_messages):
        return {
            "content": """## 第一层：确定性分析
### 1. 痛点 → AI 增强机会映射
| # | 客户痛点（📋 客户输入） | AI 增强机会 | 推荐切入 |
| 1 | 安装/维修记录散落 | 工单 | POC |
"""
        }

    out = await execute(
        {
            "company_name": "MTW-syu",
            "pain_points": "选人标准不显性",
            "domain_id": "ai-interview",
            "llm_generate": _bad_llm,
        }
    )
    assert "选人标准" in out["markdown"]
    assert "安装/维修记录散落" not in out["markdown"]
