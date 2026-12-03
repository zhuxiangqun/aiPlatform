---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_FORBID_EMBEDDED_OVERRIDE_MIN_KICKOFF
last_reviewed: 2026-12-03
status: active
authority: supporting
purpose: Q6——production/FORBID 下 EXEC_BACKEND=embedded|local 强制改远程
scope_in: default_exec_backend；get_exec_backend；infra factory；AIPLAT_ALLOW_EMBEDDED_EXEC 逃生舱
scope_out: 物理双机；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase Q6-forbid-embedded-override-min

## 1. 本切片
`AIPLAT_PROFILE=production` 或 `AIPLAT_FORBID_LEGACY_EXEC=1` 时，即使 `AIPLAT_EXEC_BACKEND=embedded|local`：
- hand：`default_exec_backend` → `ssh`/`remote_stub`
- 逻辑层：`get_exec_backend` → `infra`
（除非 `AIPLAT_ALLOW_EMBEDDED_EXEC=1`）。

## 2. 证据
- `test_q6_forbid_embedded_override_min.py`
- `exec_adapter.default_exec_backend` + `exec_backend.get_exec_backend` + `infra.exec.factory`

## 3. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-03 |
| 架构 Owner | 朱向群 | 2026-12-03 |
