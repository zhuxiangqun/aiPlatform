---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_DEFAULT_PATH_MIN_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: 默认路径收敛 min——code tool 默认 infra.exec；F1 余量计量脚本
scope_in: CodeExecutionTool 默认路径；production_depth；check_f1_harness_residual；§91h
scope_out: 不宣称 Q3/Q6 达标；不删 apps/exec_drivers；不改双机/Cluster
owner: 朱向群
version: 1.0
---

# Phase default-path-min 启动纪要（4+3）

> 规划：[`harness-os-infra-managed-agents.md`](../../architecture/plans/harness-os-infra-managed-agents.md) — 产品默认路径 + Q3 计量。

## 1. 本切片决议

| 项 | 决议 |
|----|------|
| **#4 默认路径** | `CodeExecutionTool` **一律先** `ensure_exec_handle` / `execute_via_handle`；legacy 仅 `AIPLAT_ALLOW_LEGACY_EXEC=1` 且非生产/非 FORBID |
| **#3 Q3 计量** | 新增 `scripts/check_f1_harness_residual.py`；`architecture_guard` §91h 阻断 **未登记** 顶层包 |
| Q 状态 | Q6/Q3 **仍部分**；本切片只把「默认走 OS 路径」与「余量可计量」落地 |

## 2. 证据

```bash
PYTHONPATH=aiPlat-core:aiPlat-infra python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_q6_default_infra_exec.py \
  aiPlat-core/core/tests/unit/test_harness/test_q6_legacy_exec_forbid.py -q
python3 scripts/check_f1_harness_residual.py
```

## 3. 非目标

- 不标 Q6/Q3 `达标`
- 不要求第二物理机 / 生产 Cluster HA
- 不物理删除 `apps/exec_drivers`（仍供 ALLOW / healthcheck / security_evidence）
