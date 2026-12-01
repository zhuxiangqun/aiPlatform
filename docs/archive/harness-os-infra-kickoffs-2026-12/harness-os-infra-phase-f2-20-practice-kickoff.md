---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_20_PRACTICE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-20——harness/practice 决议：PraxisRecorder 留内核（keep-observe）
scope_in: 更新 F1 disposition 备注；BOUNDARY 说明；loop caller 路径确认
scope_out: 不宣称 Q3 达标；不物理迁出；不改录制语义
owner: 朱向群
version: 1.0
---

# Phase F2-20 启动纪要 — practice/PraxisRecorder keep-observe

> 规划：Phase F2 keep-observe 续。前置：F2-19 actions→agents。对照：F2-14 tools。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 现状 | harness 仅 `recorder.py`（PraxisRecorder / PraxisSession / PraxisStep） |
| 处置 | **keep-observe**（非 relocate） |
| 理由 | 唯一生产 caller 为 `execution/loop/base.py`；session 级 syscall/决策录制属 Loop 可观测机制，不是业务应用面 |
| 对照 | 与 F1 allowlist 中 `execution` / `observability` 同层意图 |

**验收**：F1 yaml/md 标注 keep-observe（F2-20 已决议）；BOUNDARY 写明「仅 PraxisRecorder」；loop import 路径不变。

## 2. 非本切片

- 迁入 `observability/` 包（可远期 consolidate）  
- 改 Praxis 字段 / 回放产品化  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
