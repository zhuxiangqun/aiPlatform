---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_79_EVO_BASELINE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-79——evo_compute 子模块：baseline → apps/evaluation/evo_compute_baseline
scope_in: 单文件迁出；harness shim；facade/tests canonical
scope_out: 不整包迁 evo_compute；不宣称闭环升级/E2
owner: 朱向群
version: 1.0
---

# Phase F2-79 启动纪要 — evo_compute/baseline → apps/evaluation

> 规划：F2-78 已迁 suite；本切片迁闭环 KPI 基线 measure/suite/gate。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `evo_compute/baseline.py` → `apps/evaluation/evo_compute_baseline.py` |
| 理由 | 闭环成熟度 KPI 基线落盘与门槛门属 Eval 产品面 |
| 兼容 | harness/evo_compute/baseline 薄 shim |
| 生产 | facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- evolution_engine / ga / pso / gp / ais / budget / safety 等算法与机制核

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
