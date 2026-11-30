---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_32_RAG_DIAGNOSIS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-32——evaluation 厚包子模块：rag_diagnosis → apps/evaluation
scope_in: rag_diagnosis 迁出；harness shim；materials_chat/syscall canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-32 启动纪要 — rag_diagnosis → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-27/30 已迁 rag_evaluator/diagnostics。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `rag_diagnosis.py` → `core/apps/evaluation/` |
| 理由 | 轻量 RAG 根因诊断属 Eval 产品面；与 self_review/hallucination 同包 |
| 兼容 | `harness/evaluation/rag_diagnosis` 薄 shim |
| 生产 | materials_chat / evaluation syscall → canonical |

**验收**：`from core.apps.evaluation.rag_diagnosis import diagnose_rag_quality`；shim 兼容。

## 2. 非本切片

- system_health / policy / 其余辅助模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
