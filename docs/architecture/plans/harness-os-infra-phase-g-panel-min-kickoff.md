---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_G_PANEL_MIN_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Phase G 续——失败域聚合诊断 API（面板最小面，非产品 UI）
scope_in: CoreFacade get_failure_domain_aggregate；GET /diagnostics/failure-domains；夹具
scope_out: 不宣称治理面板产品化；不宣称 Q2 达标；不做管理端新页面
owner: 朱向群
version: 1.0
---

# Phase G-panel-min 启动纪要

> 前置：Phase G `failure_attribution` + Q2 kill 路径。

## 1. 本切片

| 项 | 落点 |
|----|------|
| Facade | `get_failure_domain_aggregate` → `aggregate_failure_domains` |
| 诊断 API | `GET /diagnostics/failure-domains?session_id=` |
| 夹具 | `test_failure_attribution_g.py::test_facade_failure_domain_aggregate` |

## 2. 非本切片

- 管理端治理面板 UI  
- 跨 session 全局聚合看板  
- Q2「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
