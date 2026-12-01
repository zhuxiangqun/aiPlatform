---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q4_B3_COMPRESS_VIEW_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: Q4/B3——压缩视图不删 Session 事件日志；夹具锁定契约
scope_in: 夹具 test_session_b3_compress_view；STATUS#Q4 证据行；不改生产压缩算法
scope_out: 真实多 worker E2E；不宣称 Q4 达标
owner: 朱向群
version: 1.0
---

# Phase Q4-B3 启动纪要 — 压缩视图不删 log

> STATUS#Q4 剩余项之一。本切片用夹具证明：压缩只影响模型窗口，`get_events` 仍完整。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `test_session_b3_compress_view.py`：emit → 窗口压缩 → `get_events` 不变 |
| 生产改动 | **无**（契约已在 `get_events` docstring） |
| 证据 | pytest 夹具；STATUS#Q4 补一行 |

## 2. 非本切片

- 多 worker cattle E2E  
- Q4 标「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
