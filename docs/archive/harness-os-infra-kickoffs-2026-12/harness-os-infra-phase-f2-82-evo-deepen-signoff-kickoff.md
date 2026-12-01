---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_82_EVO_DEEPEN_SIGNOFF_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-82——evo_compute 子模块：deepen_signoff → apps/evaluation/evo_compute_deepen_signoff
scope_in: 单文件迁出；harness shim；facade/suite/tests canonical
scope_out: 不整包迁 evo_compute；不宣称 G*/E2；不迁 coverage/regression/algorithm 核
owner: 朱向群
version: 1.0
---

# Phase F2-82 启动纪要 — evo_compute/deepen_signoff → apps/evaluation

> 规划：F2-81 已迁 deepen_closeout；本切片迁生产加深 D4 签批包。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evo_compute/deepen_signoff.py` → `apps/evaluation/evo_compute_deepen_signoff.py` |
| 理由 | D4 HITL/L4 签批与就绪评估属 Eval 产品面 |
| 兼容 | harness/evo_compute/deepen_signoff 薄 shim；`__init__` 惰性再导出防环 |
| 生产 | facade / evo_compute_suite → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- coverage / regression / holdout / negatives_suite 等其余评测面
- evolution_engine / ga / pso / gp / ais / budget / safety 等算法与机制核

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
