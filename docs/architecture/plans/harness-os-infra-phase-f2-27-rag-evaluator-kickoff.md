---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_27_RAG_EVALUATOR_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-27——evaluation 厚包子模块：rag_evaluator → apps/evaluation
scope_in: rag_evaluator 迁出；harness shim；facade/pipeline_eval/kb_eval canonical；registry/CAPABILITIES 路径
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation；不改 RAG 评分语义
owner: 朱向群
version: 1.0
---

# Phase F2-27 启动纪要 — rag_evaluator → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-23..26 已迁 runner/protocol/gold/hallucination。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `rag_evaluator.py` → `core/apps/evaluation/` |
| 理由 | RAG 样本评测属 Eval 产品面；与 hallucination 同包 |
| 兼容 | `harness/evaluation/rag_evaluator` 薄 shim |
| 生产 | CoreFacade / pipeline_eval / kb_eval_ops → canonical |

**验收**：`from core.apps.evaluation.rag_evaluator import get_rag_evaluator`；shim 兼容。

## 2. 非本切片

- self_heal_gate / rag_diagnostics_collector 等其余子模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
