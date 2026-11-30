---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q2_KILL_HAND_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Q2 最小切片——真杀 hand 子进程后 core 仍存活并可重试
scope_in: embedded spawn_hand + kill_hand；manager/adapter API；夹具证明 brain≠hand
scope_out: 不宣称 Q2 达标；不做治理面板；不接 Redis；不杀 StageSandbox 生产路径全量改写
owner: 朱向群
version: 1.0
---

# Phase Q2-kill-hand 启动纪要

> 规划验收：「杀沙箱进程 ≠ 杀 core 进程；Agent 收到可理解错误并可重试」。  
> 前置：C `sandbox_dead` + G 归因。

## 1. 本切片

| 项 | 落点 |
|----|------|
| `spawn_hand` | embedded 拉起真实 OS 子进程（sleep worker） |
| `kill_hand` | backend/manager/adapter：SIGKILL hand；返回后 execute→`sandbox_dead` |
| 夹具 | brain pid 仍活；hand pid 已死；可 re-provision + ping |

**验收**：`test_q2_kill_hand.py` 绿。

## 2. 非本切片

- 面板产品化  
- Docker/SSH 真杀全覆盖  
- Q2「达标」宣称  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
