---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F5_REMEASURE_Q7_CBH_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q3/F5——Q7-cbh 后 F1 余量再计量（非整季退出）
scope_in: check_f1_harness_residual --json/--fail-on-unlisted；STATUS/plan 同步
scope_out: F1 overturn；season_day≥90 退出；宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F5-remeasure-q7-cbh

## 1. 本切片
在 Q7-coord-brain-hosts-min（`1c47cd0c`）合入后重跑 F1 余量计量；确认 `unlisted_hits=0`；Q3 仍「部分」。

## 2. 证据
```bash
python3 scripts/check_f1_harness_residual.py --json
python3 scripts/check_f1_harness_residual.py --fail-on-unlisted
```
预期要点（以命令输出为准）：`season_day≈3`；`unlisted_hits=0`；`allowlist_out_hits` = keep-observe 计数（约 17）。

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
