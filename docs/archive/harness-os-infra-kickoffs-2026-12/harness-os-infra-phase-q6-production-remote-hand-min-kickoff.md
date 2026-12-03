---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_PRODUCTION_REMOTE_HAND_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q6——production/FORBID 默认远程 hand（非 embedded）
scope_in: default_exec_backend；infra factory；remote_stub/ssh；夹具
scope_out: 物理双机 VPC runner；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase Q6-production-remote-hand-min

## 1. 本切片
`AIPLAT_PROFILE=production` 或 `AIPLAT_FORBID_LEGACY_EXEC=1` 时，默认 backend 为 `ssh`（有 host）或 `remote_stub`，`ensure_exec_handle` → `is_remote=True`。

## 2. 证据
- `test_q6_production_remote_hand_min.py`
- `exec_adapter.default_exec_backend` + `infra.exec.factory`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
