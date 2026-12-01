---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_151_KNOWLEDGE_EVOLUTION_RUNNER_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-151——knowledge 子模块：evolution_runner → apps/evaluation
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 knowledge；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-151 启动纪要 — evolution_runner → apps/evaluation

> 规划：F2-150 之后；本切片迁 演化运行器。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evolution_runner` → `apps/evaluation/evolution_runner` |
| 理由 | 演化运行器 |
| 兼容 | harness/knowledge 薄 shim |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps。

## 2. 非本切片

- web_result_quality（F2-152）等  
- wiki_engine / domain_router / 检索栈留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
