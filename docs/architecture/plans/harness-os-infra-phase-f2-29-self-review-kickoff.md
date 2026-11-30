---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_29_SELF_REVIEW_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-29——evaluation 厚包子模块：self_review → apps/evaluation
scope_in: self_review 迁出；harness shim；materials_chat/agent/syscall canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation；不改规则语义
owner: 朱向群
version: 1.0
---

# Phase F2-29 启动纪要 — self_review → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-23..28 已迁 runner…self_heal_gate。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `self_review.py` → `core/apps/evaluation/` |
| 理由 | 生成后质量旗标属 Eval 产品面；与 hallucination 同包 |
| 兼容 | `harness/evaluation/self_review` 薄 shim |
| 生产 | materials_chat / integration.agent / evaluation syscall → canonical |

**验收**：`from core.apps.evaluation.self_review import self_review`；shim 兼容。

## 2. 非本切片

- rag_diagnostics_collector / 其余评测辅助模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
