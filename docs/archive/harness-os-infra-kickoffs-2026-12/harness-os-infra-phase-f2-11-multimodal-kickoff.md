---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_11_MULTIMODAL_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-11——harness/multimodal 迁出至 core/apps/multimodal（媒体/语音应用面）
scope_in: integrator/media_ops/media_skill_handlers/trigger/voice_loop → apps/multimodal；harness + 根 media_* shim；生产 caller 改 canonical
scope_out: 不宣称 Q3 达标；不迁 agents/tools/digital_human；不改媒体 Skill 语义
owner: 朱向群
version: 1.0
---

# Phase F2-11 启动纪要 — multimodal → apps/multimodal

> 规划：Phase F2。前置：F2-1..10（含 F2-4 media_* → multimodal）。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `harness/multimodal` → `core/apps/multimodal` |
| 理由 | 媒体/语音 Skill 与 bridge 属应用面；F1 `relocate-apps` |
| 兼容 | `harness/multimodal` 薄 shim；根 `media_*.py` 改指 apps |
| 生产 | CoreFacade / true_test / factory_* / voice_loop_tool → canonical |

**验收**：shim + canonical import；voice_loop / media handler 夹具绿。

## 2. 非本切片

- `agents/` / `tools/` / `digital_human/` 迁出  
- ASR/媒体 pipeline 语义变更  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
