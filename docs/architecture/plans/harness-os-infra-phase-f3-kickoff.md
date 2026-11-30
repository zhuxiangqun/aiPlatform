---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F3_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F3——harness/index.md 固化 substrate vs runtime kernel 与 MUST NOT 设备实现
scope_in: 更新 aiPlat-core/docs/harness/index.md；对齐 F2-1..14 结清态；STATUS/F1 勾选
scope_out: 不宣称 Q3 达标；不改代码路径；不做 F5 季度复测数字刷新
owner: 朱向群
version: 1.0
---

# Phase F3 启动纪要 — harness/index substrate vs kernel

> 规划：Phase F。前置：F1 归档 + **F2-1..14** relocate-apps 主线结清。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `aiPlat-core/docs/harness/index.md` 写清 **Substrate（infra）** vs **Runtime Kernel（harness）** |
| MUST NOT | 设备实现（docker/bwrap/seatbelt/`os_sandbox` 直调）+ 领域回答策略下沉 |
| 对齐 | 链到 F1 allowlist；注明 F2 迁出结果（document/multimodal/agents/ops…；tools keep-observe） |
| 验收 | index 节可读；STATUS/Q3 证据列勾 F3；无代码语义变更 |

## 2. 非本切片

- F5 季度 ratchet 数字复测  
- keep-observe 包（knowledge/evo_compute/…）物理迁出  
- G 产品 UI  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
