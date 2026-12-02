---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_WORKFLOWS_BUILDER_APPS_KB_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: workflows CRUD/toggle/sign · builder sessions create/chat · apps create/delete/register · kb.slack · delivery archive
scope_in: workflows.create|update|delete|toggle_enabled|sign；builder.sessions.create|chat；apps.create|delete|register_from_studio；kb.slack.query；delivery.kb_health.archive；单测
scope_out: prompts.run 薄代理；onboarding set_*；pipeline /run；物理双机
owner: 朱向群
version: 1.0
---

# Phase workflows-builder-apps-kb-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `workflows.create` / `update` / `delete` / `toggle_enabled` / `sign` | CoreFacade note |
| `builder.sessions.create` / `chat` | CoreFacade note（confirm 已走 service） |
| `apps.create` / `delete` / `register_from_studio` | CoreFacade note |
| `kb.slack.query` | CoreFacade note |
| `delivery.kb_health.archive` | CoreFacade note |
| 单测 | `test_workflows_builder_apps_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
