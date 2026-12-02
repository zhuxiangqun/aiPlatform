---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_PROMPT_APP_BATCH_DELETE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: prompt.app template/category/instance/seed/optimize/sign + builder batch-delete Session notes
scope_in: prompt.app.template_create|update|delete|copy|sign|publish；prompt.app.category_create|delete；prompt.app.instance_create|update|delete；prompt.app.seed|scenario_tags_seed|optimize；builder.projects.batch_delete；单测
scope_out: suite-gate；pipeline /run；prompts.run 主路径已剥；物理双机；create_graph_entity 多分支
owner: 朱向群
version: 1.0
---

# Phase prompt-app-batch-delete-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `prompt.app.template_create` / `update` / `delete` / `copy` / `sign` | CoreFacade note |
| `prompt.app.category_create` / `delete` | CoreFacade note |
| `prompt.app.instance_create` / `update` / `delete` | CoreFacade note |
| `prompt.app.seed` / `scenario_tags_seed` / `optimize` | CoreFacade note |
| `builder.projects.batch_delete` | CoreFacade note |
| 单测 | `test_prompt_app_batch_delete_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
