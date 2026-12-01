---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_PROJECT_CANCEL_HITL_DB_SESSION_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: project cancel 走 cancel_pipeline；HITL resolve DB 路径写 pipeline_hitl
scope_in: pipeline_execution.pipeline_cancel / pipeline_hitl_resolve；单测；STATUS Q4
scope_out: 不宣称 Q4 达标
owner: 朱向群
version: 1.0
---

# Phase project-cancel-hitl-db-session 启动纪要

| 项 | 决议 |
|----|------|
| `/{project_id}/cancel` | 优先 `cancel_pipeline`（含 Session）；fallback 直写 `pipeline_cancelled` |
| `hitl-resolve` DB 路径 | 无本机 engine 时直写 `pipeline_hitl` |
| Q4 | **仍部分** |
