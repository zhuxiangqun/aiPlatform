---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_BUILDER_ONT_ACTION_PROMPT_APPROVE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: builder HITL approve/reject + ontology CR + FDE action approval + prompt template publish 登记 Session
scope_in: builder.approve_stage/reject_stage；ontology.governance.cr_approve/reject；fde.actions.approval_approve/reject；prompt.app.template_publish；单测
scope_out: 不宣称 Q4 达标；跳过 authz-pilot dual-sign 门；jobs_api/prompts.run_template 薄代理仍跳过
owner: 朱向群
version: 1.0
---

# Phase builder-ont-action-prompt-approve-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `builder.approve_stage` / `reject_stage` | service 汇聚点 `note_external_resume`（覆盖 project/session/team HITL 路由） |
| `ontology.governance.cr_approve` / `cr_reject` | `note_external_resume` |
| `fde.actions.approval_approve` / `approval_reject` | `note_external_resume` |
| `prompt.app.template_publish` | `note_external_resume` |
| 单测 | `test_builder_ont_action_prompt_approve_session_note.py` |
| Q4 | **仍部分** |
