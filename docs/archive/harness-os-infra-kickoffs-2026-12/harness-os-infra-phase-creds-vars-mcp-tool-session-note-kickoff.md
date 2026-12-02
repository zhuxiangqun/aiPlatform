---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_CREDS_VARS_MCP_TOOL_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: credentials/variables create · memory longterm · learning profile · tool sign/reload · mcp enable/install · diagnostics git commit 登记 Session
scope_in: credentials.create；variables.create；memory.longterm.add；wiki.learning.profile.save；workspace.tools.sign|reload；mcp.servers.enable；mcp.installer.install；diagnostics.repo.git_commit；单测
scope_out: 不宣称 Q4 达标；跳过 wait_join、dry-run、CRUD 批量删除、pipeline /run、jobs_api；credential note 不含密钥
owner: 朱向群
version: 1.0
---

# Phase creds-vars-mcp-tool-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `credentials.create` / `variables.create` | CoreFacade note（凭据不写 key） |
| `memory.longterm.add` / `wiki.learning.profile.save` | CoreFacade note |
| `workspace.tools.sign` / `workspace.tools.reload` | CoreFacade note |
| `mcp.servers.enable` / `mcp.installer.install` | CoreFacade note |
| `diagnostics.repo.git_commit` | CoreFacade note |
| 单测 | `test_creds_vars_mcp_tool_session_note.py` |
| Q4 | **仍部分** |
