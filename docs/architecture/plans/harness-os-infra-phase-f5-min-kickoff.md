---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F5_MIN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F5-min——Q3 季起算后首个 M5 ratchet 检查点（F2/F3 结清后，非整季退出）
scope_in: 刷新 F1 M5 表数字；yaml m5_checkpoint；机读 disposition=relocate-done
scope_out: 不宣称 Q3 达标（未满两季 allowlist 外清零）；不做 keep-observe 物理迁出
owner: 朱向群
version: 1.0
---

# Phase F5-min 启动纪要 — M5 季中检查点

> 规划：Phase F / M5。前置：F1 起算 2026-11-30；**F2-1..14** + **F3** 已结。  
> 本切片是**季中检查点**（约 D+1），不是 90 天整季复测，**不得**据此把 Q3 标「达标」。

## 1. 本切片

| 指标 | 2026-11-30 基线 | 2026-12-01 检查点 | 方向 |
|------|-----------------|-------------------|------|
| A2 全表 | 15 | 15 | — |
| A2 open/partial | 0 | **0** | ↓ 已持平 |
| A2 keep-observe | 1（A2-14） | 1 | — |
| relocate-apps **未结** | ≥8 候选 | **0**（机读 `relocate-done`；当日续 F2-15..18→12） | ↓ |
| keep-observe 顶层包 | ~25 | 21（F2-18 后） | 季内观察 |
| C5 新增 bypass | 0 | **0**（`check_exec_isolation_bypass.py`） | 不升 |
| F3 文档 | 未结 | **已结** | ↑ |

**验收**：F1 md/yaml 含检查点列；`relocate-done` 可机读计数；STATUS/Q3 注明「F5-min 检查点、非整季退出」。

## 2. 非本切片

- 满季（~90d）第二次复测 / Q3 退出条件判定  
- keep-observe → relocate 立项  
- G 产品 UI  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
