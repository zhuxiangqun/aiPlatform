---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F4_DEBT_1_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F4-debt-1——去掉 consumer 对 sentence_transformers/CrossEncoder 的直载回退；收窄 baseline
scope_in: tool_selector / memory.embedding / retrieval syscall；baseline 仅留 adapter+finetune
scope_out: 不把 Infra*Adapter 加载迁入 infra（另立）；不改 finetune 训练导入
owner: 朱向群
version: 1.0
---

# Phase F4-debt-1 启动纪要 — 收窄模型库直载

> F4-min 已有 ratchet。本切片消 **consumer 旁路直载**，永久豁免仅保留指定 adapter + finetune。

## 1. 本切片

| 文件 | 改动 |
|------|------|
| `tool_selector.py` | 去掉 SentenceTransformer 回退 |
| `memory/embedding.py` | adapter 失败 → hash，不直载 |
| `syscalls/retrieval.py` | 去掉 CrossEncoder 旁路 |
| `f4_layer_guards_baseline.txt` | 9→5（仅 adapter+finetune） |

## 2. 非本切片

- `InfraEmbeddingAdapter` 等改为调用 `aiPlat-infra` LLM embed API  
- apps/finetune 去 transformers  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
