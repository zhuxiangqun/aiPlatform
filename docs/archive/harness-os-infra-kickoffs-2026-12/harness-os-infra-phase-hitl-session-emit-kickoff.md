---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_HITL_SESSION_EMIT_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: HITL pause/approve/reject 写入 pipeline_hitl Session 事件；runs auto-resume 登记
scope_in: PipelineEngine._audit_hitl；HITL paused 点；runs.auto_resume note
scope_out: 不宣称 Q4 达标；不改 HITL 业务语义
owner: 朱向群
version: 1.0
---

# Phase hitl-session-emit 启动纪要

| 项 | 决议 |
|----|------|
| `_audit_hitl` | `emit_session_event(..., event_type=pipeline_hitl)` |
| HITL paused | 调用 `_audit_hitl(..., hitl_paused)` |
| runs auto-resume | `note_external_resume(source=runs.auto_resume)` |
| Q4 | **仍部分** |
