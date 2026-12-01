---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_26_HALLUCINATION_TRACKER_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-26——evaluation 厚包子模块：hallucination_tracker → apps/evaluation
scope_in: hallucination_tracker 迁出；harness shim；syscall/llm/diagnostics/agents canonical；registry/CAPABILITIES 路径
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation；不改 NLI 语义
owner: 朱向群
version: 1.0
---

# Phase F2-26 启动纪要 — hallucination_tracker → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-23..25 已迁 runner/protocol/gold。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `hallucination_tracker.py` → `core/apps/evaluation/` |
| 理由 | 幻觉核查属 Eval 产品面；与 runner/gold 同包 |
| 兼容 | `harness/evaluation/hallucination_tracker` 薄 shim |
| 生产 | Facade / syscalls / llm / diagnostics / materials_chat → canonical |

**验收**：`from core.apps.evaluation.hallucination_tracker import get_hallucination_tracker`；shim 兼容；相关单测绿。

## 2. 非本切片

- rag_evaluator / self_heal_gate 等其余子模块  
- 与 `apps/eval` 服务树进一步合并  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
