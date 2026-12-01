---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_3_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: F2-3——根 evolution_engine.py 收敛到 evo_compute/
scope_in: git mv → evo_compute/evolution_engine.py；根 shim；生产 caller 改 canonical
scope_out: 不重构夜间流水线语义；不迁 media_*；不宣称 Q3 达标；不新建顶层包
owner: 朱向群
version: 1.0
---

# Phase F2-3 启动纪要 — evolution_engine → evo_compute

> 规划：Phase F2。前置：F2-1/F2-2。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | 根 `evolution_engine.py` → `harness/evo_compute/evolution_engine.py` |
| 理由 | 同属演化机制；`evo_compute` 已 allowlist；避免再开顶层包 |
| 兼容 | 根路径薄 re-export shim |
| 生产 | server / cron / online_evolution → canonical |

**验收**：shim + canonical import 均可；相关单元/接线测绿。

## 2. 非本切片

- 改夜间流水线步骤语义  
- `media_*.py` consolidate  
- evo_compute 算法模块重构  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
