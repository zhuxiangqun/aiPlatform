---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F5_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F5——立满季复测流程并做 F2-171 后进度快照；season_day≈1，不宣称 90d/Q3 退出
scope_in: 机读 recount disposition；刷新 F1 M5 表与 yaml checkpoint；STATUS#Q3 注明仍「部分」
scope_out: 不宣称 Q3 达标；不把 keep-observe 真核强迁；不改生产代码路径
owner: 朱向群
version: 1.0
---

# Phase F5 启动纪要 — 满季复测流程 + 进度快照（非退出）

> 规划：Phase F / M5。前置：F1 起算 2026-11-30；F2-1..171 + F3 + F5-min。  
> **满季（~90d）条件未满足**（本日 season_day≈1）。本切片：(1) 固化满季复测检查单；(2) 记录 F2-171 后进度数字。  
> **禁止**据此把 Q3 标「达标」。

## 1. 满季复测检查单（下次 season_day≥90 执行）

| # | 检查项 | 证据 |
|---|--------|------|
| 1 | `harness-f1-allowlist.yaml` 机读 `disposition` 计数 | `relocate-done` / `keep-observe` |
| 2 | A2 open/partial = 0（keep-observe 例外清单不变或收紧） | a2 表 + yaml |
| 3 | C5 新增 bypass = 0 | `python3 scripts/check_exec_isolation_bypass.py` |
| 4 | allowlist 外无新增「未决议」顶层厚包 | F1 md §迁移候选 |
| 5 | Q3 四要素仍满足或有豁免文书 | STATUS#Q3 |
| 6 | 真核 keep-observe 有观察笔记（非静默 drift） | ✅ `…-f5-keep-observe-notes.md`（2026-12-01；非整季退出） |

**满季退出判定**：仅当 #1–#5 全绿 **且** season_day≥90 才可改 Q3→达标；否则保持「部分」。

## 2. 本日进度快照（2026-12-01，post F2-171）

| 指标 | 2026-11-30 基线 | F5-min | **F5-progress（本日）** | 方向 |
|------|-----------------|--------|-------------------------|------|
| A2 全表 | 15 | 15 | **15** | — |
| A2 open/partial | 0 | 0 | **0** | 持平 |
| A2 keep-observe | 1（A2-14） | 1 | **1** | — |
| relocate-apps **未结** | ≥8 | 0 | **0** | 持平 |
| `relocate-done`（机读） | — | 17 | **17** | 持平（F2-165..171 为子模块剥离，不增顶层 disposition） |
| keep-observe 顶层包（机读） | ~25 | 20→机读 **17** | **17** | 对齐机读 |
| C5 新增 bypass | 0 | 0 | **0**（`check_exec_isolation_bypass.py`） | 不升 |
| F3 文档 | 未结 | 已结 | **已结** | — |
| knowledge 产品+外围 | 未剥 | 进行中 | **F2-105..171 已结；真核 keep-observe** | ↑ |

**验收**：本 kickoff 入库；yaml 增加 `m5_checkpoint_f5_progress_2026_12_01`；F1 md / managed-agents / STATUS#Q3 同步「F5 流程已立、满季未到、Q3 仍部分」。

## 3. 非本切片

- season_day≥90 的正式满季退出签字  
- keep-observe 真核（wiki_engine / fact_ledger / evo honesty 等）物理迁出  
- G 产品 UI  

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
