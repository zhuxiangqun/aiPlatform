---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q2_SSH_PKILL_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Q2 续——SSH spawn_hand + 远程 kill -9（真远程 pkill 路径，夹具可测）
scope_in: ssh spawn_hand；kill_hand → remote kill；夹具 monkeypatch _ssh_run
scope_out: 不宣称 Q2 达标；不做治理面板；不要求 CI 连真实 SSH 主机
owner: 朱向群
version: 1.0
---

# Phase Q2-ssh-pkill 启动纪要

> 前置：Q2-kill-hand（embedded）+ Q2-kill-remote（handle 失效）。

## 1. 本切片

| 项 | 落点 |
|----|------|
| `ssh.spawn_hand` | 远程 `sleep` 后台 + 回传 pid → `handle.meta["hand_pid"]` |
| `ssh.kill_hand` | 有 pid 则 `_ssh_run("kill -9 <pid>")`；始终丢弃 handle → `sandbox_dead` |
| 夹具 | `test_q2_kill_hand.py::test_ssh_spawn_hand_and_remote_pkill`（monkeypatch `_ssh_run`） |

## 2. 非本切片

- CI 连真实远程主机杀进程  
- 治理面板  
- Q2「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
