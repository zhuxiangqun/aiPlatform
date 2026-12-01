---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_122_KNOWLEDGE_SCENARIO_SELECTOR_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-122——knowledge 子模块：scenario_selector → apps/evaluation
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 knowledge；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-122 启动纪要 — scenario_selector → apps/evaluation

> 规划：F2-121 之后；本切片迁 场景选择器/价值象限。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `scenario_selector` → `apps/evaluation/scenario_selector` |
| 理由 | 场景选择器/价值象限 |
| 兼容 | harness/knowledge 薄 shim |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps。

## 2. 非本切片

- 审计/门禁/导出等  
- wiki_engine / domain_router / 检索栈留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
