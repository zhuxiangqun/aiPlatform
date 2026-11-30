---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_E2_REDIS_LEASE_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: E2 续——跨机 session writer 租约（Redis 可选后端）
scope_in: session_lease Redis backend；AIPLAT_SESSION_LEASE_BACKEND；file 默认保留；夹具
scope_out: 不宣称分布式共识/强一致；不强制生产必须 Redis；不改 resume 语义以外的调用面
owner: 朱向群
version: 1.0
---

# Phase E2-redis 启动纪要 — 跨机 writer 租约

> 前置：E2 文件租约已接线 `resume_session`。STATUS：跨机 Redis 仍待。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 默认 | `file`（`~/.aiplat/session_leases/`） |
| Redis | `AIPLAT_SESSION_LEASE_BACKEND=redis` + URL（`AIPLAT_SESSION_LEASE_REDIS_URL` 或 `AIPLAT_CACHE_REDIS_URL`） |
| 语义 | SET NX + EX；同 worker 可续约；冲突 → `SessionWriterConflict` |
| 失败 | backend=redis 且连不上 → acquire **fail-closed**（禁止静默退回 file 跨机双写） |

**验收**：`test_session_lease_e2_redis.py`（假客户端）绿；既有 file 测不回归。

## 2. 非本切片

- Redis Cluster / Redlock  
- 强制生产默认 Redis  
- Q1「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
