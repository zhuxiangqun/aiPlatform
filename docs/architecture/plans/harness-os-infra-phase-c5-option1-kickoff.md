---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_C5_OPTION1_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: C5 选项① 推进——生产路径 OS sandbox 经 Exec Adapter；非全量零依赖宣称
scope_in: StageSandbox/Local/DockerExecDriver 经 Adapter；os_sandbox+docker CLI wrap；allowlist 更新
scope_out: 不宣称 os_sandbox 物理迁 infra；不宣称 Q3 达标；不宣称选项①「绝对零依赖」若仍存在 keep 探针
owner: 朱向群
version: 1.0
---

# Phase C5① 启动纪要 — OS sandbox 经 Adapter

> 规划：C5 二选一之 **选项①** 推进。  
> 前置：C5② 守卫 + allowlist（`harness-os-infra-phase-c-kickoff.md`）。

## 1. 本切片动作

| ID | 动作 | 落点 |
|----|------|------|
| C5①-a | `wrap_os_sandbox_cmd` / `sandbox_required_error_type` | `exec_adapter.py` |
| C5①-b | StageSandbox / LocalExecDriver 去直 import | `sandbox.py` / `local.py` |
| C5①-c | `run_docker_cli` | `exec_adapter.py`（唯一 docker CLI） |
| C5①-d | DockerSandbox / DockerExecDriver 经 Adapter | `sandbox.py` / `docker.py` |
| C5①-e | allowlist | adapter wrap + facade/depth keep；清 a2-02/03/07/debt |
| C5①-f | skill_simulator / git_pusher | `run_docker_cli_sync` |

## 2. 验收对照

① 手路径无直 `os_sandbox` / docker subprocess　② skill_simulator/git_pusher 经 adapter　③ `check_exec_isolation_bypass.py --ci` 0 error　④ allowlist 无 migrate 债。

## 3. 非本切片

- `os_sandbox.py` 物理迁 `infra.exec`  
- facade/production_depth 只读探针迁出  
- Q3「达标」

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
