---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_84_EVO_REGRESSION_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-84——evo_compute 子模块：regression → apps/evaluation/evo_compute_regression
scope_in: 单文件迁出；harness shim；facade/suite canonical；__init__ 惰性再导出
scope_out: 不整包迁 evo_compute；不宣称 G2/E2；不迁 holdout/algorithm 核
owner: 朱向群
version: 1.0
---

# Phase F2-84 启动纪要 — evo_compute/regression → apps/evaluation

> 规划：F2-83 已迁 coverage；本切片迁冻结回归门。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evo_compute/regression.py` → `apps/evaluation/evo_compute_regression.py` |
| 理由 | G2 冻结 regression 集自动门属 Eval 产品面 |
| 兼容 | harness/evo_compute/regression 薄 shim；`__init__` 惰性再导出防环 |
| 生产 | facade / evo_compute_suite → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- holdout / holdout_dataset / negatives_suite 等其余评测面
- evolution_engine / ga / pso / gp / ais / budget / safety 等算法与机制核

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
