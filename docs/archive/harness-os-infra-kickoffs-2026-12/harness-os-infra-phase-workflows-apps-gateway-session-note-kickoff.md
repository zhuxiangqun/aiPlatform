---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_WORKFLOWS_APPS_GATEWAY_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: workflows/apps/builder start + gateway execute/dlq 登记 Session
scope_in: workflows.execute/stop；apps.run；builder.sessions.start；gateway.execute；gateway.dlq.retry；单测
scope_out: 不宣称 Q4 达标；禁 platform→harness 直 import；prompts.run 已由 prompt.app.run 覆盖
owner: 朱向群
version: 1.0
---

# Phase workflows-apps-gateway-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `workflows.execute` / `workflows.stop` | `note_external_resume` via CoreFacade |
| `apps.run` | `note_external_resume` |
| `builder.sessions.start` | `note_external_resume`（resume 仍为 `builder.http`） |
| `gateway.execute` / `gateway.dlq.retry` | `note_external_resume` |
| 单测 | `test_platform_workflows_apps_gateway_session_note.py` |
| Q4 | **仍部分** |
