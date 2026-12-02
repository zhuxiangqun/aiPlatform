---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_MEMORY_SESSION_TEAM_PIN_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: memory sessions/team/pin/rules · knowledge collections.update · adapters create/update/test · credentials/variables update 登记 Session
scope_in: memory.sessions.create；memory.team_brain.publish；memory.ide_capture；memory.pins.create；memory.rules.update；knowledge.collections.update；adapters.create|update|test；credentials.update；variables.update；单测
scope_out: 不宣称 Q4 达标；跳过 search/list/GET、CRUD 批量删除、pipeline /run；credential note 不含密钥
owner: 朱向群
version: 1.0
---

# Phase memory-session-team-pin-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `memory.sessions.create` | CoreFacade note（store + MemoryManager 双路径） |
| `memory.team_brain.publish` / `memory.ide_capture` | CoreFacade note |
| `memory.pins.create` / `memory.rules.update` | CoreFacade note |
| `knowledge.collections.update` | CoreFacade note |
| `adapters.create` / `update` / `test` | CoreFacade note（不含 api_key） |
| `credentials.update` / `variables.update` | CoreFacade note |
| 单测 | `test_memory_session_team_pin_session_note.py` |
| Q4 | **仍部分** |
