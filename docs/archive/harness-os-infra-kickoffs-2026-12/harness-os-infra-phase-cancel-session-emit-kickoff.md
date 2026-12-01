---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_CANCEL_SESSION_EMIT_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: cancel_pipeline / runs.cancel 写入 pipeline_cancelled Session 事件
scope_in: CoreFacade.cancel_pipeline；runs.cancel；单测；STATUS Q4
scope_out: 不宣称 Q4 达标；不改 execution_store cancel 语义
owner: 朱向群
version: 1.1
---

# Phase cancel-session-emit 启动纪要

| 项 | 决议 |
|----|------|
| `cancel_pipeline` | best-effort `emit_session_event(..., pipeline_cancelled)` |
| `runs.cancel` | 若存在 Pipeline run，同样写 Session |
| Q4 | **仍部分** |
