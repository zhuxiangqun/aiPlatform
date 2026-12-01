---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F4_DEBT_2_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F4-debt-2——InfraEmbeddingAdapter 去掉 ST 直载，委托 infra.llm.local_embedding
scope_in: infra/llm/local_embedding.py；adapter 委托；LocalLLMClient 共用；baseline 去掉 embedding adapter
scope_out: reranker/audio 迁 infra；finetune 去 transformers；不宣称 F4 全绿
owner: 朱向群
version: 1.0
---

# Phase F4-debt-2 启动纪要 — embedding 加载进 infra

> 承接 F4-debt-1（consumer 清零）。本切片把 **embedding ST 加载点** 收进 `aiPlat-infra`。

## 1. 本切片

| 项 | 改动 |
|----|------|
| `infra/llm/local_embedding.py` | `load_local_embedding_model` / `encode_texts_sync` |
| `InfraEmbeddingAdapter` | 委托 infra；源码无 `sentence_transformers` |
| `LocalLLMClient` | `_get_embedding_model` 共用同一入口 |
| F4 baseline | 去掉 `infra_embedding_adapter.py` |

## 2. 非本切片

- CrossEncoder / Whisper 迁 infra（F4-debt-3+）  
- finetune 去 transformers  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
