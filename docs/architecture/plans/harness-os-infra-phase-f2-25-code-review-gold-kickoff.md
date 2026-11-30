---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_25_CODE_REVIEW_GOLD_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-25——evaluation 厚包子模块：code_review_gold → apps/evaluation
scope_in: code_review_gold 迁出；harness shim；facade/scripts/eval service/tests canonical；registry/CAPABILITIES 路径
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation；不改 gold 评测语义
owner: 朱向群
version: 1.0
---

# Phase F2-25 启动纪要 — code_review_gold → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-23..24 已迁 runner/protocol。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `code_review_gold.py` → `core/apps/evaluation/` |
| 理由 | ReviewBench 黄金集评测属 Eval 产品面；与 runner/protocol 同包 |
| 兼容 | `harness/evaluation/code_review_gold` 薄 shim |
| 生产 | CoreFacade / scripts / apps/eval / gold_profile_gate → canonical |

**验收**：`from core.apps.evaluation.code_review_gold import run_code_review_gold_eval`；shim 兼容；相关单测绿。

## 2. 非本切片

- hallucination_tracker / rag_evaluator 等其余子模块  
- 与 `apps/eval` 服务树进一步合并  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
