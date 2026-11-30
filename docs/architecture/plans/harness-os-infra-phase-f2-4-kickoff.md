---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_4_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: F2-4——根 media_*.py 收敛到 harness/multimodal/
scope_in: media_ops + media_skill_handlers → multimodal/；根 shim；生产 caller 改 canonical
scope_out: 不改 ffmpeg 语义；不新建顶层 media 包；不宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F2-4 启动纪要 — media_* → multimodal

> 规划：Phase F2。前置：F2-1/2/3。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | 根 `media_ops.py` / `media_skill_handlers.py` → `harness/multimodal/` |
| 理由 | `multimodal` 已 allowlist；同属媒体 I/O；避免再开顶层包 |
| 兼容 | 根路径薄 re-export shim |
| 生产 | facade / true_test / factory_* / test_executor → canonical |

**验收**：shim + canonical import；`test_media_skill_handlers_vocab` 等绿。

## 2. 非本切片

- 拆薄 handler 目录结构  
- 迁 `document/` / 其他 F1 候选  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
