---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_81_EVO_DEEPEN_CLOSEOUT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-81——evo_compute 子模块：deepen_closeout → apps/evaluation/evo_compute_deepen_closeout
scope_in: 单文件迁出；harness shim；facade/suite/tests canonical
scope_out: 不整包迁 evo_compute；不宣称 G*/E2；不迁 deepen_signoff/algorithm 核
owner: 朱向群
version: 1.0
---

# Phase F2-81 启动纪要 — evo_compute/deepen_closeout → apps/evaluation

> 规划：F2-80 已迁 exit_readiness；本切片迁生产加深 D5 工程轨收口。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evo_compute/deepen_closeout.py` → `apps/evaluation/evo_compute_deepen_closeout.py` |
| 理由 | D5 track closeout / 套件收口属 Eval 产品面 |
| 兼容 | harness/evo_compute/deepen_closeout 薄 shim |
| 生产 | facade / evo_compute_suite → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- deepen_signoff / coverage / regression / holdout 等其余评测面
- evolution_engine / ga / pso / gp / ais / budget / safety 等算法与机制核

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
