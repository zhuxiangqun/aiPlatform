---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_G_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Phase G 启动——失败域归因（session/brain/hand/provider）最小切片
scope_in: attribution API、sandbox_dead 接线、production_depth 探针
scope_out: 不宣称完整 OTEL/治理面板产品化；不替代 D-vault
owner: 朱向群
version: 1.0
---

# Phase G 启动纪要 — 可观测与归因

> 规划：[`harness-os-infra-managed-agents.md`](../../architecture/plans/harness-os-infra-managed-agents.md) Phase G。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 词汇 | 失败层 `session` / `brain` / `hand` / `provider`；stall 仍用 `llm`/`tool`/`policy`（不新开枚举文件） |
| 符号 | `attribute_failure` / `aggregate_failure_domains` / `record_session_failure_attribution`（内部） |
| 接线 | `map_sandbox_dead` → hand 归因；`build_production_depth_report` 探针 |
| 复用 | syscall 既有 `trace_id`；Session `stall_domain` |

**验收（本切片）**：一次 `sandbox_dead` 可判定 **hand**；session 事件可聚合 by_stall/by_layer。

## 2. 非本切片

- 治理面板 UI 产品化  
- infra 全量 substrate span 回传标准化  
- 完整 ELK 接入  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
