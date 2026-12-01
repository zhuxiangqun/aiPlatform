---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_85_EVO_HOLDOUT_DATASET_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-85——evo_compute 子模块：holdout_dataset → apps/evaluation/evo_compute_holdout_dataset
scope_in: 单文件迁出；harness shim；facade/suite canonical；__init__ 惰性再导出
scope_out: 不整包迁 evo_compute；不同时迁 holdout（下一切片）
owner: 朱向群
version: 1.0
---

# Phase F2-85 启动纪要 — evo_compute/holdout_dataset → apps/evaluation

> 规划：F2-84 已迁 regression；本切片先迁版本化 holdout 分区数据集（holdout 依赖方）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evo_compute/holdout_dataset.py` → `apps/evaluation/evo_compute_holdout_dataset.py` |
| 理由 | D2 版本化 holdout 分区属 Eval 产品面 |
| 兼容 | harness shim；`__init__` 惰性再导出防环 |
| 生产 | facade / suite → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- holdout / negatives_suite / battery / drill（后续切片）
- honesty / algorithm 核 keep-observe

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
