---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_RESTORE_FACT_STATE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: revision-restore / fact-state transition / execution snapshot restore 登记 Session
scope_in: fde.revision_restore.request/approve；fde.fact_state.review/lifecycle/claim_transition；platform.execution_snapshots.restore；单测
scope_out: 不宣称 Q4 达标
owner: 朱向群
version: 1.0
---

# Phase restore-fact-state-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `fde.revision_restore.request` / `approve` | `note_external_resume` via CoreFacade |
| `fde.fact_state.review_transition` / `lifecycle_transition` / `claim_transition` | `note_external_resume` |
| `platform.execution_snapshots.restore` | `note_external_resume` |
| 单测 | `test_restore_fact_state_session_note.py` |
| Q4 | **仍部分** |
