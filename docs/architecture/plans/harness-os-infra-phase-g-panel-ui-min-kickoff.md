---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_G_PANEL_UI_MIN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: G-panel-ui-min——管理端最小失败域诊断页（消费 failure-domains API）
scope_in: Diagnostics/FailureDomains 页；路由/菜单/API client；session_id 查询
scope_out: 不宣称 Q2 达标；不做跨 session 全局看板；不改归因语义
owner: 朱向群
version: 1.0
---

# Phase G-panel-ui-min 启动纪要

> 前置：G-panel-min API（`GET /diagnostics/failure-domains`）。

## 1. 本切片

| 项 | 落点 |
|----|------|
| 页面 | `frontend/src/pages/Diagnostics/FailureDomains.tsx` |
| API | `diagnosticsApi.getFailureDomains({ session_id })` |
| 入口 | 诊断概览卡片 + 侧栏「失败域」+ `/diagnostics/failure-domains` |

**验收**：输入 session_id 可拉取 by_stall / by_layer / samples；build 绿。

## 2. 非本切片

- 实时 WS 推送  
- CI 真主机杀 hand 联调  
- Q2「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
