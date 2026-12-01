---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F4_DEBT_4_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F4-debt-4——InfraAudioAdapter 去掉 faster_whisper/openai-whisper 直载，委托 infra.llm.local_whisper
scope_in: infra/llm/local_whisper.py；adapter 委托；baseline 去掉 audio adapter
scope_out: finetune 去 transformers；PaddleOCR 另立；不宣称 F4「无豁免」
owner: 朱向群
version: 1.0
---

# Phase F4-debt-4 启动纪要 — Whisper 加载进 infra

> 承接 F4-debt-3。本切片把 **STT Whisper 加载点** 收进 `aiPlat-infra`。

## 1. 本切片

| 项 | 改动 |
|----|------|
| `infra/llm/local_whisper.py` | load / detect / faster+openai transcribe |
| `InfraAudioAdapter` | 委托 infra；无 whisper 直载 |
| F4 baseline | 仅留 `apps/finetune/*` |

## 2. 非本切片

- finetune 去 transformers（训练面永久豁免）  
- OCR/Paddle 迁 infra（若守卫扩展再立）  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
