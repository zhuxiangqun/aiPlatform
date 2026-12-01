---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_150_KNOWLEDGE_KNOWLEDGE_EVOLUTION_LLM_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-150——knowledge 子模块：knowledge_evolution_llm → apps/evaluation
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 knowledge；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-150 启动纪要 — knowledge_evolution_llm → apps/evaluation

> 规划：F2-149 之后；本切片迁 知识演化 LLM。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `knowledge_evolution_llm` → `apps/evaluation/knowledge_evolution_llm` |
| 理由 | 知识演化 LLM |
| 兼容 | harness/knowledge 薄 shim |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps。

## 2. 非本切片

- evolution_runner（F2-151）等  
- wiki_engine / domain_router / 检索栈留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
