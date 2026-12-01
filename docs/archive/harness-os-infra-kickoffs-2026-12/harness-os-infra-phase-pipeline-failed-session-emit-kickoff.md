---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_PIPELINE_FAILED_SESSION_EMIT_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: pipeline HTTP 失败 / orphan / stale-pause / recovery-fail 写 Session
scope_in: pipeline_execution._emit_pipeline_session；run/stage-op fail；orphan 全路径
scope_out: 不宣称 Q4 达标
owner: 朱向群
version: 1.1
---

# Phase pipeline-failed-session-emit 启动纪要

| 项 | 决议 |
|----|------|
| `_emit_pipeline_session` | 共享 best-effort 入口（支持 non_progress） |
| `pipeline.run` / `stage-operation` 异常 | `pipeline_failed` |
| orphan executing | `pipeline_failed` |
| stale paused → expired | `pipeline_cancelled`（non_progress） |
| recovery fail | `pipeline_failed` |
| Q4 | **仍部分** |
