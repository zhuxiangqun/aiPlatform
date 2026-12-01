---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_83_EVO_COVERAGE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-83——evo_compute 子模块：coverage → apps/evaluation/evo_compute_coverage
scope_in: 单文件迁出；harness shim；facade/suite/live_sources/digital_human canonical
scope_out: 不整包迁 evo_compute；不宣称 G2/L4；不迁 regression/holdout/algorithm 核
owner: 朱向群
version: 1.0
---

# Phase F2-83 启动纪要 — evo_compute/coverage → apps/evaluation

> 规划：F2-82 已迁 deepen_signoff；本切片迁评测/FDE 覆盖率探针。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evo_compute/coverage.py` → `apps/evaluation/evo_compute_coverage.py` |
| 理由 | Eval/FDE coverage probe 属 Eval 产品面 |
| 兼容 | harness/evo_compute/coverage 薄 shim |
| 生产 | facade / suite / live_sources / digital_human → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- regression / holdout / negatives_suite 等其余评测面
- evolution_engine / ga / pso / gp / ais / budget / safety 等算法与机制核

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
