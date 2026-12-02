---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_DIAGNOSIS_FDE_ACCEPT_ASK_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: diagnosis cases create/collect/recommendations · fde.acceptance.signoff · fde.ask 登记 Session
scope_in: diagnosis.cases.create|collect|recommendations；fde.acceptance.signoff；fde.ask；单测
scope_out: 不宣称 Q4 达标；跳过 remediate(禁)、bootstrap-test-data、CRUD list/get、pipeline /run
owner: 朱向群
version: 1.0
---

# Phase diagnosis-fde-accept-ask-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `diagnosis.cases.create` / `collect` / `recommendations` | CoreFacade note |
| `fde.acceptance.signoff` | CoreFacade note |
| `fde.ask` | CoreFacade note |
| 单测 | `test_diagnosis_fde_ask_session_note.py`（fde.ask 夹具） |
| Q4 | **仍部分** |
