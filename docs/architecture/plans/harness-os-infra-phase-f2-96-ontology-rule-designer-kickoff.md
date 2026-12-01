---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_96_ONTOLOGY_RULE_DESIGNER_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-96——ontology_engine 子模块：rule_prompt+rule_designer → apps/evaluation
scope_in: 迁出；harness shim；caller/tests → canonical
scope_out: 不整包迁 ontology_engine；不宣称 Q3/relocate-done
owner: 朱向群
version: 1.0
---

# Phase F2-96 启动纪要 — rule_prompt+rule_designer → apps/evaluation

> 规划：F2-91 scout + F2-92 gap_detector 之后，按候选表继续产品面子模块迁出。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `rule_prompt+rule_designer` → `apps/evaluation` |
| 理由 | NL→推理规则设计簇（产品/评测/运维面） |
| 兼容 | harness/ontology_engine 薄 shim |

**验收**：canonical import；shim 兼容；路径敏感单测指向 apps。

## 2. 非本切片

- engine / graph_index / state_* / action_* / data_source 等留核  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
