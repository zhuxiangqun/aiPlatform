---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F4_DEBT_3_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F4-debt-3——InfraRerankerAdapter 去掉 CrossEncoder 直载，委托 infra.llm.local_reranker
scope_in: infra/llm/local_reranker.py；adapter 委托；baseline 去掉 reranker adapter
scope_out: audio/Whisper 迁 infra；finetune 去 transformers；不宣称 F4 全绿
owner: 朱向群
version: 1.0
---

# Phase F4-debt-3 启动纪要 — reranker 加载进 infra

> 承接 F4-debt-2。本切片把 **CrossEncoder 加载点** 收进 `aiPlat-infra`。

## 1. 本切片

| 项 | 改动 |
|----|------|
| `infra/llm/local_reranker.py` | `load_local_reranker_model` / `predict_pairs_sync` |
| `InfraRerankerAdapter` | 委托 infra；无 ST/CE 导入 |
| F4 baseline | 去掉 `infra_reranker_adapter.py` |

## 2. 非本切片

- Whisper / audio 迁 infra（F4-debt-4）  
- finetune 去 transformers  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
