---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_12_DIGITAL_HUMAN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-12——收口 harness/digital_human 文档残渣（实现早已在 apps）
scope_in: XIAOZHU.md → apps/digital_human；删除 harness 包；layer_birth 解冻；链路文档改指
scope_out: 不宣称 Q3 达标；不迁 agents/tools；不改顾问运行时语义
owner: 朱向群
version: 1.0
---

# Phase F2-12 启动纪要 — digital_human 残渣收口

> 规划：Phase F2。前置：小朱 Phase E/F（实现已在 `core/apps/digital_human/service`）；F2-1..11。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 现状 | harness 仅 `BOUNDARY.yaml` + `XIAOZHU.md`；零 `.py` |
| 目标 | `XIAOZHU.md` → `core/apps/digital_human/`；删除 `harness/digital_human/` |
| 理由 | F1 `relocate-apps`；docs-only 残渣不应占 harness 顶层包 |
| 守卫 | `layer_birth` 去掉 digital_human 包与 frozen 条目 |

**验收**：无 `harness/digital_human` 目录；产品文档链到 apps；`check_layer_birth` 绿。

## 2. 非本切片

- `agents/`（kpi/strategy）/ `tools/toolsets` 迁出  
- 顾问 prompt / 口令语义变更  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
