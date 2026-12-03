---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F5_MID_SEASON_91H_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q3/F5——季中 §91h keep-observe 快照（非整季退出）
scope_in: check_f1_harness_residual --fail-on-unlisted；更新 F5 笔记 season_day
scope_out: F1 overturn；season_day≥90 退出；宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F5 mid-season §91h

## 1. 本切片
季起算 2026-11-30 → 2026-12-03 约 day≈3；刷新 keep-observe 观察笔记；§91h 继续阻断 UNLISTED。

## 2. 证据
```bash
python3 scripts/check_f1_harness_residual.py --fail-on-unlisted
```

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
