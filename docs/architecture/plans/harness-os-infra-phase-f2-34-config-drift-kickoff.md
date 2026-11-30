---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_34_CONFIG_DRIFT_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-34——evaluation 厚包子模块：config_drift_detector → apps/evaluation
scope_in: config_drift_detector 迁出；harness shim；server/diagnostics/system_health canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation
owner: 朱向群
version: 1.0
---

# Phase F2-34 启动纪要 — config_drift_detector → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-33 已迁 system_health。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `config_drift_detector.py` → `core/apps/evaluation/` |
| 理由 | 配置漂移检测属 Eval/健康产品面；被 SystemHealth 消费 |
| 兼容 | `harness/evaluation/config_drift_detector` 薄 shim |
| 生产 | server cron / diagnostics / system_health → canonical |

**验收**：`from core.apps.evaluation.config_drift_detector import ConfigDriftDetector`；shim 兼容。

## 2. 非本切片

- policy / workbench / 其余辅助模块  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
