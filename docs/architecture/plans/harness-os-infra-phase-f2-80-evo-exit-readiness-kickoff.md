---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_80_EVO_EXIT_READINESS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-80——evo_compute 子模块：exit_readiness → apps/evaluation/evo_compute_exit_readiness
scope_in: 单文件迁出；harness shim；facade/suite/tests canonical
scope_out: 不整包迁 evo_compute；不宣称 G0–G3/E2 complete；不迁 algorithm 核
owner: 朱向群
version: 1.0
---

# Phase F2-80 启动纪要 — evo_compute/exit_readiness → apps/evaluation

> 规划：F2-79 已迁 baseline；本切片迁 G0–G3 出口就绪诚实锁。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evo_compute/exit_readiness.py` → `apps/evaluation/evo_compute_exit_readiness.py` |
| 理由 | G0–G3 exit readiness 门槛门属 Eval 产品面 |
| 兼容 | harness/evo_compute/exit_readiness 薄 shim |
| 生产 | facade / evo_compute_suite → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- deepen_closeout / deepen_signoff / coverage / regression / holdout 等其余评测面（后续切片）
- evolution_engine / ga / pso / gp / ais / budget / safety 等算法与机制核

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
