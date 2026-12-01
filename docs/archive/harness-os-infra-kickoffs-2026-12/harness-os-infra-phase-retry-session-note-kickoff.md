---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_RETRY_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: runs.retry 登记 Session（note_external_resume + Pipeline 父 run external_resume）
scope_in: runs.retry；单测；STATUS Q4
scope_out: 不宣称 Q4 达标；不改 harness.execute 语义
owner: 朱向群
version: 1.0
---

# Phase retry-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `runs.retry` | `note_external_resume(source=runs.retry)` + 父 Pipeline run 时 `external_resume` |
| Q4 | **仍部分** |
