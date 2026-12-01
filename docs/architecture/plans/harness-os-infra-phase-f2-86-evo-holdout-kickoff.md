---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_86_EVO_HOLDOUT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-86——evo_compute 子模块：holdout → apps/evaluation/evo_compute_holdout
scope_in: 单文件迁出；harness shim；facade/suite/battery canonical；__init__ 惰性
scope_out: 不整包迁 evo；不迁 negatives/battery/drill（后续）
owner: 朱向群
version: 1.0
---

# Phase F2-86 启动纪要 — evo_compute/holdout → apps/evaluation

> 规划：F2-85 已迁 holdout_dataset；本切片迁 Holdout 确认检验。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evo_compute/holdout.py` → `apps/evaluation/evo_compute_holdout.py` |
| 理由 | Holdout 确认检验属 Eval 产品面 |
| 兼容 | harness shim；`__init__` 惰性 `_HOLDOUT_EXPORTS` 改指向 apps |
| 生产 | facade / suite / battery → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- negatives_suite / battery / drill
- honesty keep-observe（机制锁，多算法核依赖）

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
