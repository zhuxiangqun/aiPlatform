---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_28_SELF_HEAL_GATE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-28——evaluation 厚包子模块：self_heal_gate → apps/evaluation
scope_in: self_heal_gate 迁出；harness shim；facade/diagnostics/server/file syscall canonical；registry/CAPABILITIES 路径
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation；不改自愈策略语义
owner: 朱向群
version: 1.0
---

# Phase F2-28 启动纪要 — self_heal_gate → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-23..27 已迁 runner…rag_evaluator。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `self_heal_gate.py` → `core/apps/evaluation/` |
| 理由 | 自愈门控属 Eval/健康产品面；与评测结果联动 |
| 兼容 | `harness/evaluation/self_heal_gate` 薄 shim |
| 生产 | CoreFacade / diagnostics / server / file syscall → canonical |

**验收**：`from core.apps.evaluation.self_heal_gate import SelfHealGate`；shim 兼容。

## 2. 非本切片

- self_review / rag_diagnostics_collector 等其余子模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
