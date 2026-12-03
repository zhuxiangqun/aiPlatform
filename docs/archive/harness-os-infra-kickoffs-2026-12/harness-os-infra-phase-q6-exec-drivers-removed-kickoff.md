---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_EXEC_DRIVERS_REMOVED_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q6——物理删除 apps/exec_drivers + TTFT APM-min
scope_in: 删 local/docker/ssh/registry；PREFER_DOCKER→CLI；healthcheck stub；APM JSONL/EventBus
scope_out: 不宣称 Q6 达标；远程 hand 生产化
owner: 朱向群
version: 1.0
---

# Phase Q6-exec-drivers-removed + TTFT-apm-min

## 1. 本切片
- 物理删除 `core/apps/exec_drivers/`；§91g baselines 置空
- `code.py` / `security_facade` / `security_evidence` 去 legacy 依赖
- TTFT：`$AIPLAT_HOME/apm/ttft/{sid}.jsonl` + EventBus

## 2. 证据
- `test_q6_exec_drivers_removed.py` / `test_q6_ttft_apm_min.py`
- `python3 scripts/check_legacy_exec_drivers.py` → 0 callers

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
