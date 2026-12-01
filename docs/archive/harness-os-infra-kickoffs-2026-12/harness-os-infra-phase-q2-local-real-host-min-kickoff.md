---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q2_LOCAL_REAL_HOST_MIN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q2——开发者本机当真主机验真杀 hand（非 CI runner）
scope_in: test_q2_local_real_host_min；ops 脚本；AIPLAT_HOST_ID；证据回执；STATUS 标注本地已验
scope_out: CI 真主机；第二台物理机；不宣称 Q2 达标
owner: 朱向群
version: 1.0
---

# Phase Q2-local-real-host-min 启动纪要

> STATUS#Q2「CI 真主机仍非本切片」。本切片用**开发者电脑**做本地真机验收，显式与 CI 分离。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 真机 | 本机 OS（`AIPLAT_HOST_ID=dev-<hostname>`） |
| 金路径 | spawn 真子进程 → `kill_exec_hand` → brain 活 / hand 死 → 归因 `hand` → `receipt.json` |
| 入口 | `bash scripts/ops_q2_local_real_host_check.sh` |
| CI | **仍待**；本切片不宣称 CI 真主机 |

## 2. 非本切片

- GitHub Actions / 专用 runner 真主机  
- Q2 标「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
