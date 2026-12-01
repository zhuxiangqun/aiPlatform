---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F4_MIN_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F4-min——层边界守卫 ratchet（infra↛harness；core↛直载模型库）
scope_in: scripts/check_f4_layer_guards.py；STATUS/Q3 证据；与 check_exec_isolation_bypass 并列
scope_out: 不宣称全绿；不迁 keep-observe；不满季 F5 退出
owner: 朱向群
version: 1.0
---

# Phase F4-min 启动纪要 — 层边界守卫

> Phase F 表：F1/F3/F5 已结；F4 补最小可机读守卫。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `python3 scripts/check_f4_layer_guards.py` → 0 |
| 覆盖 | infra 禁 `core.harness`；core 生产禁 `sentence_transformers` / `transformers` / `faster_whisper` / `PaddleOCR` |
| 并存 | `check_exec_isolation_bypass.py`（C5/CLI）仍独立 |

## 2. 非本切片

- 满季 Q3 退出  
- 真核物理迁出  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
