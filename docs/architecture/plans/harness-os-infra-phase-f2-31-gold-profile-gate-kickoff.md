---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_31_GOLD_PROFILE_GATE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-31——evaluation 厚包子模块：gold_profile_gate → apps/evaluation
scope_in: gold_profile_gate 迁出；harness shim；facade/agent_config_diff/tests canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-31 启动纪要 — gold_profile_gate → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-25 已迁 code_review_gold。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `gold_profile_gate.py` → `core/apps/evaluation/` |
| 理由 | 同档位黄金集门禁属 Eval 产品面；紧贴 code_review_gold |
| 兼容 | `harness/evaluation/gold_profile_gate` 薄 shim |
| 生产 | CoreFacade / agent_config_diff → canonical |

**验收**：`from core.apps.evaluation.gold_profile_gate import evaluate_gold_profile_gate`；shim 兼容；单测绿。

## 2. 非本切片

- system_health / policy / 其余辅助模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
