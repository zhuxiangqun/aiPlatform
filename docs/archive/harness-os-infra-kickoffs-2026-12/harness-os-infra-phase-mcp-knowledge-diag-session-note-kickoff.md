---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_MCP_KNOWLEDGE_DIAG_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: mcp disable · workspace mcp enable/disable · knowledge collections.create · diagnostics changeset.record/git.branch 登记 Session
scope_in: mcp.servers.disable；workspace.mcp.servers.enable|disable；knowledge.collections.create；diagnostics.repo.changeset.record；diagnostics.repo.git.branch；单测
scope_out: 不宣称 Q4 达标；跳过 wait_join、dry-run、CRUD 批量、pipeline /run、jobs_api；approval_required 早返不 note
owner: 朱向群
version: 1.0
---

# Phase mcp-knowledge-diag-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `mcp.servers.disable` | CoreFacade note |
| `workspace.mcp.servers.enable` / `disable` | CoreFacade note（disable 补齐缺失 return） |
| `knowledge.collections.create` | CoreFacade note（sid=collection.id） |
| `diagnostics.repo.changeset.record` / `git.branch` | CoreFacade note（sid=change_id；成功路径） |
| 单测 | `test_mcp_knowledge_diag_session_note.py` |
| Q4 | **仍部分** |
