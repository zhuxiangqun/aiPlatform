---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q2_KILL_REMOTE_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Q2 续——remote_stub / SSH kill_hand（远程 hand 死 ≠ brain 死）
scope_in: remote_stub+ssh kill_hand；夹具扩展；A2-15 收口笔记
scope_out: 不宣称 Q2 达标；不做面板；不要求真实远程主机杀进程；不删 apps/exec_drivers/ssh
owner: 朱向群
version: 1.0
---

# Phase Q2-kill-remote 启动纪要

> 前置：Q2-kill-hand（embedded 真杀 OS 子进程）。

## 1. 本切片

| 项 | 落点 |
|----|------|
| `remote_stub.kill_hand` | 丢弃 handle → `sandbox_dead`；可 re-provision |
| `ssh.kill_hand` | 同上（handle 失效；远程 OS 杀进程仍属主机策略） |
| 夹具 | `test_q2_kill_hand.py` 增 remote/ssh 用例 |

## 2. 非本切片

- 真实 SSH 主机上 pkill 远程 worker  
- 治理面板  
- Q2「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
