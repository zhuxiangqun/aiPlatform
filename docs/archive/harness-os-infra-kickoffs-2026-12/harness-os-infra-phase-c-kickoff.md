---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_C_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Phase C 启动收口——远程 hand 夹具选型 + C5 路径 + Exec API 落点
scope_in: 夹具选型、C1/C5 切片边界、非宣称全量迁完
scope_out: 不替代契约；不宣称 Q2/Q6 达标
owner: 朱向群
version: 1.0
---

# Phase C 启动纪要 — Exec → infra

> 对应开放项：A0 附录「远程 hand 夹具选型」；A-决议 §4。  
> 规划：[`harness-os-infra-managed-agents.md`](../../architecture/plans/harness-os-infra-managed-agents.md) Phase C。

## 1. 远程 hand 夹具选型（写死）

| 项 | 决议 |
|----|------|
| **CI / 自动化金路径夹具** | **`remote_stub`**（`infra.exec.backends.remote_stub`） |
| 满足最小定义 | `is_remote=True`；经 infra handle；结果路径**不**走本机 docker/bwrap/seatbelt 子进程 |
| 生产候选（env） | **`ssh`** 已进 `infra.exec.backends.ssh`（`AIPLAT_SSH_HOST`）；legacy `exec_drivers/ssh.py` 仍存，待 C5 wrap 清零 |
| 本地 DX | **`embedded`** 同构 API（`is_remote=False`，不算远程 hand） |
| 环境变量 | `AIPLAT_EXEC_FIXTURE=remote_stub` / `AIPLAT_EXEC_BACKEND=…`；code 工具可 `AIPLAT_EXEC_VIA_INFRA=1` |
| 首次 tool 接线 | `sys_tool_call` 对 code/terminal/… → `ensure_exec_handle`；`CodeExecutionTool` 在 fixture/VIA_INFRA 时走 infra |

**不以**「纯对话零沙箱」为 C 完成条件（假门槛）。

## 2. C5 路径（本切片）

选规划 **选项②**：存量标 migrate/keep（A2 allowlist）+ **守卫禁新增**直 import/`docker|bwrap|sandbox-exec` subprocess。  
选项①：**部分推进**（2026-11-30）— StageSandbox/LocalExecDriver 经 Adapter；见 `harness-os-infra-phase-c5-option1-kickoff.md`。docker CLI 清零仍待，**不**宣称选项①完成。

守卫：`scripts/check_exec_isolation_bypass.py` + `scripts/baselines/exec_isolation_bypass_allowlist.yaml`。

## 3. C1 落点（本切片）

| 符号 | 位置 | 说明 |
|------|------|------|
| `provision` / `execute` / `teardown` / `ensure_handle` | `aiPlat-infra/infra/exec/` | 内部能力面 |
| `ensure_exec_handle` / `execute_via_handle` | `core/harness/execution/exec_adapter.py` | Harness Adapter（内部符号） |
| 接线 | `pipeline_engine` 仅当 `stage.sandbox=True` | lazy：对话默认不 provision |
| `sandbox_dead` | `FailoverReason.sandbox_dead` + `InfraErrorCode.EXEC_SANDBOX_DEAD` + `CoreErrorCode.TOOL_SANDBOX_DEAD` | 不新开枚举文件 |

## 4. 非本切片

- StageSandbox / docker CLI 物理迁出  
- SSH 后端并入 `infra.exec`  
- 完整 Q6 TTFT 线上埋点产品化（夹具已可测）  
- D-min 凭证出站  

## 5. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
