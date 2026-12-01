---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_PIPELINE_FAILED_SESSION_EMIT_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: pipeline HTTP 失败路径与 orphan cleanup 写 pipeline_failed Session
scope_in: pipeline_execution._emit_pipeline_session；run/stage-op fail；orphan
scope_out: 不宣称 Q4 达标
owner: 朱向群
version: 1.0
---

# Phase pipeline-failed-session-emit 启动纪要

| 项 | 决议 |
|----|------|
| `_emit_pipeline_session` | 共享 best-effort 入口 |
| `pipeline.run` / `stage-operation` 异常 | `pipeline_failed` |
| orphan cleanup | 重启打断 executing → `pipeline_failed` |
| Q4 | **仍部分** |
