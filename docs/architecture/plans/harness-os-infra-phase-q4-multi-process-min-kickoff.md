---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q4_MULTI_PROCESS_MIN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q4——真 OS 双进程 file lease + cattle resume 最小夹具（非多机/非 Redis Cluster）
scope_in: test_session_q4_multi_process_min；spawn 子进程持锁 → 父冲突 → 释放/硬杀过期 → resume；STATUS#Q4
scope_out: 多机 E2E；Redis Cluster；K8s 滚动；不宣称 Q4 达标
owner: 朱向群
version: 1.0
---

# Phase Q4-multi-process-min 启动纪要

> 承接 multi-worker-min（同进程双 worker_id）。本切片升到 **真 OS 多进程**，仍用 file lease。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 模拟 | `multiprocessing` spawn；子=`worker-proc-1`，父=`worker-proc-2` |
| 金路径 | 子持锁写进度 → 父 `resume_session` 冲突 → 子释放 → 父续跑；硬杀 + 过期窃取 |
| 生产改动 | **无** |

## 2. 非本切片

- 多机 / Redis Cluster  
- Q4 标「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
