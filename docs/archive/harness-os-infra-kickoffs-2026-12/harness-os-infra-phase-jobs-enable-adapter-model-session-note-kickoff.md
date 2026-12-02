---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_JOBS_ENABLE_ADAPTER_MODEL_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: jobs create/enable/disable · adapters.models.add 登记 Session
scope_in: jobs.create；jobs.enable；jobs.disable；adapters.models.add；单测（jobs.enable）
scope_out: 不宣称 Q4 达标；跳过 jobs_api thin cancel 旁路、CRUD 批量删除、pipeline /run；jobs.run 已有 note
owner: 朱向群
version: 1.0
---

# Phase jobs-enable-adapter-model-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `jobs.create` / `enable` / `disable` | CoreFacade note |
| `adapters.models.add` | CoreFacade note |
| 单测 | 并入 `test_adapter_creds_vars_update_session_note.py`（jobs.enable） |
| Q4 | **仍部分** |
