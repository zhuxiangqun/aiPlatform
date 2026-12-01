---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_PLUGINS_MCP_SESSION_Q6_INFRA_BACKEND_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: plugins/mcp Session 登记；get_exec_backend 在 FORBID/production 默认 infra
scope_in: plugins.run；mcp.test_invoke；registry.get_exec_backend
scope_out: 不宣称 Q4/Q6 达标；不删 apps/exec_drivers
owner: 朱向群
version: 1.0
---

# Phase plugins-mcp-session + Q6 infra-backend 启动纪要

| 项 | 决议 |
|----|------|
| `plugins.run` | `note_external_resume` + Pipeline project 时 `external_resume` |
| `mcp.test_invoke` | 有 `session_id` 时 `note_external_resume` |
| `get_exec_backend` | FORBID/production 且未 ALLOW → 返回 `infra` |
| Q4/Q6 | **仍部分** |
