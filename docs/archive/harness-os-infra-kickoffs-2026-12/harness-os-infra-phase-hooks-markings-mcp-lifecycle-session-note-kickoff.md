---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_HOOKS_MARKINGS_MCP_LIFECYCLE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: workspace hooks upsert · wiki markings/field-perm · models scoring profile · mcp lifecycle · harness runtime config/hooks/coordinators 登记 Session
scope_in: workspace.hooks.upsert；wiki.markings.set；wiki.field_permissions.set；models.scoring_profile.update；workspace.mcp.templates.create|servers.delete|upsert|reload；mcp.servers.reload；mcp.servers.seeds.install；workspace.mcp.gated_tools.confirm；harness.config/feedback.update；harness.hooks/coordinators.create；单测
scope_out: 不宣称 Q4 达标；跳过 wait_join、CRUD 批量删除、pipeline /run、jobs_api、auto-fill 对话、update_coordinator stub
owner: 朱向群
version: 1.0
---

# Phase hooks-markings-mcp-lifecycle-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `workspace.hooks.upsert` | CoreFacade note |
| `wiki.markings.set` / `wiki.field_permissions.set` | CoreFacade note |
| `models.scoring_profile.update` | CoreFacade note（仅 success） |
| MCP template create / upsert / delete / reload / seed install / gated confirm | CoreFacade note |
| `harness.config.update` / `harness.feedback.config.update` / hooks·coordinators create | CoreFacade note（`harness.py` runtime 面） |
| 单测 | `test_hooks_markings_mcp_lifecycle_session_note.py` |
| Q4 | **仍部分** |
