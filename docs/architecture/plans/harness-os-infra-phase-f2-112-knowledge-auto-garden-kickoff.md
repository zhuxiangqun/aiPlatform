---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_112_KNOWLEDGE_AUTO_GARDEN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-112——knowledge 子模块：auto_garden → apps/evaluation
scope_in: 单文件迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 knowledge；不宣称 Q3
owner: 朱向群
version: 1.0
---

# Phase F2-112 启动纪要 — auto_garden → apps/evaluation

> 规划：F2-111 之后；本切片迁 自动 Wiki 花园整理（cron/运维产品面）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `auto_garden` → `apps/evaluation/auto_garden` |
| 理由 | 自动 Wiki 花园整理（cron/运维产品面） |
| 兼容 | harness/knowledge 薄 shim |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps。

## 2. 非本切片

- doc_quality_monitor / reparse_queue 等  
- wiki_engine / domain_router 留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
