---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F5_REMEASURE_Q6_ERM_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q3/F5——Q6-erm 后 F1 余量再计量（非整季退出）
scope_in: check_f1_harness_residual --json/--fail-on-unlisted；STATUS/plan/yaml 同步
scope_out: F1 overturn；season_day≥90 退出；宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F5-remeasure-q6-erm

## 1. 本切片
在 Q6-exec-remap-markers-min（`1d5eeed78` + 读面修 `59984d9db`）与 Q7-phi 合入后重跑 F1 余量；确认 `unlisted_hits=0`；Q3 仍「部分」。

## 2. 证据
```bash
python3 scripts/check_f1_harness_residual.py --json
python3 scripts/check_f1_harness_residual.py --fail-on-unlisted
PYTHONPATH=aiPlat-core:aiPlat-infra:. python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_q3_f1_unlisted_gate_min.py -q --tb=line
```
预期要点（以命令输出为准）：`season_day≪90`；`unlisted_hits=0`；`allowlist_out_hits` = keep-observe 计数。

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
