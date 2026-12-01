---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_78_EVO_SUITE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-78——evo_compute 子模块：suite → apps/evaluation/evo_compute_suite
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 evo_compute；不宣称 G0–G3/E2 complete；不迁 evolution_engine/ga/pso 等算法核
owner: 朱向群
version: 1.0
---

# Phase F2-78 启动纪要 — evo_compute/suite → apps/evaluation

> 规划：F2-77 已结 kpipe 产品面波；本切片开 evo_compute 评测 suite/gate 迁出。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evo_compute/suite.py` → `apps/evaluation/evo_compute_suite.py` |
| 理由 | G0–G3 / production deepen / PSO baseline 套件与门槛门属 Eval 产品面 |
| 兼容 | harness/evo_compute/suite 薄 shim；算法核仍留 harness |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- evolution_engine / ga / pso / gp / ais / budget / safety / genome_registry 等算法与机制核

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
