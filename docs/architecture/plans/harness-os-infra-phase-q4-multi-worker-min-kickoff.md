---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q4_MULTI_WORKER_MIN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q4——多 worker 最小夹具（同机双 worker + file lease + resume；非真实进程集群）
scope_in: test_session_q4_multi_worker_min；组合 lease 冲突 + cattle resume + 事件完整；STATUS#Q4 证据
scope_out: 真实多进程/多机 E2E；强制 Redis；不宣称 Q4 达标
owner: 朱向群
version: 1.0
---

# Phase Q4-multi-worker-min 启动纪要

> STATUS#Q4 剩余「真实多 worker E2E」。本切片用**同进程双 worker_id** 模拟 cattle，锁定：双活写冲突 → 释放后仅凭 session_id 续跑 → 事件日志未损坏。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 模拟 | worker-1 / worker-2 不同 `worker_id`；file lease（默认） |
| 金路径 | w1 持锁写进度 → w2 `resume_session` 冲突 → w1 释放 → w2 续跑成功；`get_events` 完整 |
| 生产改动 | **无**（复用 E2 lease + B-Hard resume） |

## 2. 非本切片

- 真 OS 多进程 / K8s 滚动  
- Redis Cluster  
- Q4 标「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
