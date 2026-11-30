---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_A_INVENTORY
last_reviewed: 2026-11-30
status: draft
authority: supporting
purpose: Phase A 盘点产出（A2 设备实现调用点 / A3 Session 真相源 / A4 错误码合并草案）；非契约、非 As-Is 完成宣称
scope_in: 调用点清单、处置建议、taxonomy 映射草案
scope_out: 不代替 A-决议签字；不宣称 C/D/B 已落地
owner: 朱向群
version: 1.0
review_cycle: on-change
related:
  - docs/architecture/plans/harness-os-infra-managed-agents.md
  - docs/architecture/plans/harness-os-infra-managed-agents-a0-review.md
---

# Phase A 盘点 — A2 / A3 / A4

> **门 1 产出。** 对照规划 v1.6 §3.3 Phase A。证据日期：2026-11-30（只读 grep）。  
> **A-决议（门 2）** 仍须独立签字后，才开 B/C 大规模改动。

## A2 — Harness 内「设备实现」嫌疑点

处置列：`keep`（短期保留）/ `wrap-to-infra`（经 Adapter 调 infra Exec）/ `move`（物理迁 infra）/ `retire`（删或禁生产）。

| ID | 调用点 | 证据 | 处置建议 | 守卫须覆盖 |
|----|--------|------|----------|:----------:|
| A2-01 | `os_sandbox.build_os_sandbox_cmd` 定义 | `harness/infrastructure/os_sandbox.py:174` | wrap→move（C5） | SDK+CLI+import |
| A2-02 | `execution/sandbox.py` → `build_os_sandbox_cmd` | `sandbox.py:125-131` | wrap-to-infra | ✓ |
| A2-03 | `exec_drivers/local.py` → `build_os_sandbox_cmd` | `local.py:61-65` | wrap-to-infra | ✓ |
| A2-04 | `core_facade.get_os_sandbox_status` | `core_facade.py:17591-17599` | keep（只读状态）至 C；后改 infra 探测 | import |
| A2-05 | `production_depth` / `harness_factors` 读 sandbox 就绪 | `production_depth.py:107+`；`harness_factors.py:30` | keep（观测） | — |
| A2-06 | `DockerSandbox` / `docker run` CLI | `sandbox.py:280+`；`:353` `docker run` | wrap-to-infra | subprocess docker |
| A2-07 | `exec_drivers/docker.py` subprocess `docker` | `docker.py:49-113` | wrap-to-infra | subprocess docker |
| A2-08 | `create_sandbox` ← Pipeline | `pipeline_engine.py:847-851`（仅 `stage.sandbox=True`） | wrap（经 Exec Adapter） | — |
| A2-09 | `exec_drivers/registry` 选 docker | `registry.py:19,56` | wrap 随 driver | — |
| A2-10 | bwrap / seatbelt 包装 | `os_sandbox.py`（`bwrap`/`sandbox-exec`） | move 随 A2-01 | bwrap/seatbelt |
| A2-11 | sandbox env 剥离面过窄 | `sandbox.py:83-87` 仅 `AIPLAT_LLM_`/`OPENAI_`/`ANTHROPIC_` | D-min-1 扩面 | — |
| A2-12 | `SecretsManager.get` → `os.getenv` 回退 | `secrets_manager.py:111` | D-min-3 禁宽回退 | — |
| A2-13 | `adapter_manager` 明文 `api_key` 列/持久化 | `adapter_manager.py:25,203,343+` | D-min-2 消解明文列 | — |
| A2-14 | `security_view` 仅正则提及沙箱类名 | `security_view.py:179` | keep（知识视图） | — |
| A2-15 | `exec_drivers/ssh.py` 远端子进程 | `ssh.py:110+` | 评估：可作「远程 hand」候选 keep/wrap | — |

**计数**：设备嫌疑点 **15**（入 M5 ratchet 基线）。漏列 = 守卫盲区。

**建议守卫增量（A-决议后落地）**：除禁容器 Python SDK 外，扫描：

- `from core.harness.infrastructure.os_sandbox import`
- `create_subprocess_exec(... "docker"` / `"bwrap"` / `"sandbox-exec"`
- 新增直调 `StageSandbox`/`DockerSandbox`（非经 Exec Adapter）

---

## A3 — Session 真相源与旁路写点

### 3.1 多源表（As-Is）

| 源 | 位置 | 写入方 | 是否算「进度」候选 | 备注 |
|----|------|--------|:------------------:|------|
| `pipeline_run_events` | `pipeline_run_store.append_run_event` | Pipeline 回调 / facade | ✓ | core 侧 run 事件 |
| `pipeline_stages` / `pipeline_runs` | `upsert_stage` / `update_run_phase` | store callback | ✓ | 快照真相之一 |
| `run_events` | `execution_store.runs_mixin.append_run_event` | CoreFacade / tool 集成 | ✓/混 | 平台执行契约；与上表并行 |
| `syscall_events` | `execution_store` schema | syscall 路径 | 多为遥测；含 error 时相关 | 切片可读 |
| platform `pipeline_events` | `platform/storage/sqlite.insert_pipeline_event` | workflows 等 | ✓（产品面） | 与 core 分裂 |
| 磁盘 checkpoint | `PipelineStateMixin._snapshot` → `_* .json` | PipelineEngine | ✓ | B0 已作 resume 回退 |
| HITL 字段 | run 行 `_hitl_*` | approve/reject 路径 | ✓ | 须进门面 |
| memory / conversation | Loop / memory manager | Agent 记忆 | 通常非阶段进度 | B1 清单排除或标 non_progress |

### 3.2 旁路写点（须进 B1「进度写入判定清单」细化）

| 写点 | 文件/符号 | B 处置 |
|------|-----------|--------|
| `_persist_callback` → store | `pipeline_engine` 多处 | 适配到 `emit_session_event` |
| `_snapshot` 磁盘 | `pipeline_state._snapshot` | 门面后写或声明为 checkpoint 适配器 |
| `append_run_event`（store） | `pipeline_run_store` | 收敛为门面后端之一 |
| `execution_store.append_run_event` | `runs_mixin` / facade | 同 session 门面或显式 non_progress |
| `insert_pipeline_event` | platform sqlite | 适配或只读镜像；禁第二真相 |
| HITL pause/resume | `approve_session` / `reject_session` | 进度写入 |

### 3.3 既有缺陷（A3 必修清单）

| 项 | 状态 | 证据 |
|----|:----:|------|
| `resume_from_checkpoint` → `_load_pipeline_state` 死路径 | **已修（B0）** | `pipeline_state._load_pipeline_state`；`test_pipeline_resume_b0.py` 4 passed |
| `list_stages` 误用 | **已修（B0）** | 改 `get_stages` |

---

## A4 — Error taxonomy 合并草案（禁第三套）

### 4.1 现存三套

| 套 | 位置 | 角色 |
|----|------|------|
| `InfraErrorCode` | `aiPlat-infra/infra/exceptions.py` | 基板：DB/LLM/Vector/Cache/… |
| `CoreErrorCode` | `aiPlat-core/core/exceptions.py` | 语义：Agent/Skill/Tool/Orchestration/… |
| `FailoverReason` | `gates/error_translator.py` | LLM/工具故障分类 → 重试/降级 |

### 4.2 合并原则（草案）

1. **不新建平行枚举**；跨层契约用「域 + 既有码」。  
2. infra 抛 `InfraError(InfraErrorCode.*)`；Harness 映射为模型可见错误时用 `FailoverReason`（已接线路径保留）。  
3. Core 业务错误继续 `CoreError(CoreErrorCode.*)`。  
4. 生产路径逐步替换裸 `RuntimeError`/`ValueError`（A-决议后排期，非本盘点范围一次清完）。

### 4.3 FailoverReason ↔ 邻近码（对照，非新码）

| FailoverReason | 邻近 Infra | 邻近 Core |
|----------------|------------|-----------|
| `auth` / `auth_permanent` | `LLM_AUTH` | — |
| `rate_limit` / `overloaded` | `LLM_RATE_LIMIT` | `MODEL_RATE_LIMIT` |
| `timeout` | `LLM_TIMEOUT` / `NETWORK_TIMEOUT` | `MODEL_TIMEOUT` / `TOOL_TIMEOUT` |
| `model_not_found` | `LLM_MODEL_NOT_FOUND` | — |
| `context_overflow` / `payload_too_large` | — | `AGENT_MEMORY_OVERFLOW`（近） |
| `billing` | — | —（平台配额） |
| `server_error` / `unknown` | `LLM_CONNECTION` 等 | `MODEL_RESPONSE` |
| `format_error` / `param_out_of_range` | — | `MODEL_RESPONSE` |

**Hand 域扩展（C 接线时）**：复用/扩展 FailoverReason 或 Core `TOOL_*` 表达 `sandbox_dead`，**不**另开第四枚举文件。

### 4.4 A-决议待拍板

- [ ] 跨层对外错误 JSON 字段名（`error_code` / `failover_reason` / `layer`）  
- [ ] 哪些 syscall 强制带分类码（硬门）  
- [ ] 裸异常清零的 ratchet 基线是否单开

---

## 盘点门验收勾选

| 项 | 状态 |
|----|:----:|
| A2 全调用点表（本文件） | ☑ |
| A3 多源 + 旁路 + B0 闭环 | ☑ |
| A4 合并草案（本文件） | ☑ |
| A-决议签字（门 2） | ☑ 见 [`harness-os-infra-phase-a-resolution.md`](./harness-os-infra-phase-a-resolution.md)（2026-11-30，朱向群） |

**下一步**：Phase A **已结段** → 开 Phase B Session 门面（B0 已满足前置）。
