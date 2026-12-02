---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_BUILDER_HITL_CONFIRM_ROLLBACK_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: builder sessions HITL + projects confirm/start/approve/reject/rollback Session notes
scope_in: builder.sessions.confirm|approve_architecture|reject_architecture|approve_test_plan|reject_test_plan；builder.projects.confirm|confirm_and_build|start|approve|reject|rollback|rollback_prd；单测
scope_out: batch-delete；files.upload；execute skill；pipeline /run；物理双机
owner: 朱向群
version: 1.0
---

# Phase builder-hitl-confirm-rollback-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `builder.sessions.confirm` | CoreFacade note |
| `builder.sessions.approve_architecture` / `reject_architecture` | CoreFacade note |
| `builder.sessions.approve_test_plan` / `reject_test_plan` | CoreFacade note |
| `builder.projects.confirm` / `confirm_and_build` / `start` | CoreFacade note |
| `builder.projects.approve` / `reject` | CoreFacade note |
| `builder.projects.rollback` / `rollback_prd` | CoreFacade note |
| 单测 | `test_builder_hitl_confirm_rollback_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
