---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_STAGE_OP_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: stage-operation 登记 Session；CAPABILITIES/registry 补登 note_external_resume / get_infra_exec_health
scope_in: pipeline_execution.stage-operation；能力清单双登记
scope_out: 不宣称 Q4 达标；不改 stage-operation 引擎语义
owner: 朱向群
version: 1.0
---

# Phase stage-op-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `POST …/stage-operation` | 接受后 `note_external_resume(project_id, source=pipeline.stage_operation)` |
| 能力登记 | `note_external_resume` + `get_infra_exec_health` → CAPABILITIES + capability_registry |
| Q4 | **仍部分** |
