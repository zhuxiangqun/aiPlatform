---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_MEMORY_PLUGINS_MUTATE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: memory session/message/pin/longterm/semantic mutates + plugins.upsert Session notes
scope_in: memory.sessions.delete；memory.sessions.messages.add；memory.pins.delete；memory.longterm.update|delete；memory.semantic.forget；plugins.upsert；单测
scope_out: memory search 只读；suite-gate；pipeline /run；prompts.run；物理双机；jobs_api thin
owner: 朱向群
version: 1.0
---

# Phase memory-plugins-mutate-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `memory.sessions.delete` / `messages.add` | CoreFacade note |
| `memory.pins.delete` | CoreFacade note |
| `memory.longterm.update` / `delete` | CoreFacade note |
| `memory.semantic.forget` | CoreFacade note |
| `plugins.upsert` | CoreFacade note |
| 单测 | `test_memory_plugins_mutate_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
