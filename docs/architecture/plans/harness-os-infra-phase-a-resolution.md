---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_A_RESOLUTION
last_reviewed: 2026-11-30
status: approved
authority: supporting
purpose: Phase A 门 2 决议纪要（职责矩阵 + A2/A3/A4 处置拍板）；签字后允许开 B/C；非契约正文
scope_in: 批准结论、职责矩阵决议、taxonomy 字段名、开放项
scope_out: 不替代 system-architecture-contract；不宣称 To-Be 已落地
owner: 朱向群
version: 1.0
review_cycle: on-change
related:
  - docs/architecture/plans/harness-os-infra-managed-agents.md
  - docs/architecture/plans/harness-os-infra-phase-a-inventory.md
  - docs/architecture/plans/harness-os-infra-managed-agents-a0-review.md
---

# Phase A 决议纪要（门 2）— Harness × infra

> **独立纪要。** 规划稿 §0.3 / 盘点正文 **不能**代替本签字。  
> 盘点依据：[`harness-os-infra-phase-a-inventory.md`](./harness-os-infra-phase-a-inventory.md) v1.0。  
> 规划正文：[`harness-os-infra-managed-agents.md`](./harness-os-infra-managed-agents.md) v1.6。  
> **状态：已批准**（签字人：朱向群；日期：2026-11-30）。

## 1. 决议摘要

| 项 | 决议 |
|----|------|
| Phase A | **门 1 + 门 2 均通过**；Phase A **结段** |
| 职责矩阵 | 批准规划 §2.2 分工表为 **To-Be 约束**（仍非 CAPABILITIES） |
| A2 处置 | 批准 inventory §A2 处置列；生产路径目标 = wrap-to-infra → move（C5） |
| A3 | 批准多源表与旁路清单；B 以 **门面收敛** 为主，禁止再开平行 store |
| A4 | 批准「合并既有三套、禁第三套」；字段名见 §3 |
| 开下一阶段 | **允许**开 Phase B；C / D-min 可与 B 后期并行（仍遵守规划优先级） |
| B0 | 确认已合入，满足 B 前置 |

## 2. 职责矩阵决议（A1）

批准下列约束（与规划 §2.1–§2.2 一致；**To-Be**）：

| # | 约束 |
|---|------|
| R1 | **Harness → infra**；infra **禁止** import harness / agent / 业务 |
| R2 | infra **无** Agent 语义（无业务角色名、阶段名、artifact key 硬编码） |
| R3 | Harness **无**设备实现终态：沙箱 provision/execute、vault proxy、docker/bwrap 直调须经 infra Exec/Secret 面 |
| R4 | platform：JWT/租户/入口；权限裁决仍归 **PolicyGate 单次检查** |
| R5 | 选模只走 `best_model_for_purpose` → infra；core 不直连模型 SDK |

口诀确认：换厂家/GPU → 只动 infra；换 Agent/压缩/HITL → 只动 Harness/apps。

架构 Owner 签字：朱向群 日期：2026-11-30

## 3. A2 / A3 / A4 拍板

### 3.1 A2 设备实现

| 决议 | 内容 |
|------|------|
| 基线 | inventory **15** 项为 M5 ratchet 起点 |
| 默认处置 | A2-01/02/03/06/07/08/10 → **wrap-to-infra**（C）；A2-11/12/13 → **D-min**；观测类 keep |
| 守卫 | A-决议后允许新增守卫规则：禁新增 `os_sandbox` 直 import、subprocess `docker`/`bwrap`/`sandbox-exec`（ratchet，非全绿神话） |
| 漏列 | 发现新调用点 → 同 PR 补 inventory，否则 C5/Q3 不算过 |

### 3.2 A3 Session

| 决议 | 内容 |
|------|------|
| 真相策略 | **单一 Session 事件门面**；现有 `pipeline_run_events` / `run_events` / platform `pipeline_events` / 磁盘 checkpoint **适配进门面**，不立刻删库 |
| 进度定义 | 沿用规划 B1「进度写入判定清单」；A3 旁路表为 B1 输入 |
| 禁止 | 新建与门面平行的第三套进度 store |
| B0 | 死路径已修；B-Hard 可测加载，但仍须门面收敛后才宣称 Q4 达标 |

### 3.3 A4 Error taxonomy

| 决议 | 内容 |
|------|------|
| 原则 | **合并使用** `InfraErrorCode` + `CoreErrorCode` + `FailoverReason`；**禁止**新建平行枚举文件 |
| 对外 JSON 字段（定稿） | `layer` ∈ {`infra`,`core`,`platform`}；`error_code`（Infra/Core 码字符串）；`failover_reason`（可选，FailoverReason.value）；`message`；`trace_id`/`run_id` |
| syscall 硬门（首批） | `sys_llm_generate` / `sys_tool_call` / `sys_skill_call` 失败路径须带可分类码（FailoverReason 或 Core/Infra）；裸 `Exception` 入 ratchet 逐步清 |
| `sandbox_dead` | C 接线时用 FailoverReason 扩展值 **或** Core `TOOL_*`，**不**新开枚举模块 |
| 清零节奏 | 裸异常不清零不算 A 失败；单开 ratchet 基线由 B/C 实施 PR 带 |

## 4. 开放项（不阻塞本决议）

| 项 | 何时收口 |
|----|----------|
| contract 附录正式写入 §2.2 | 改行为前改 `system-architecture-contract`（clause-sync） |
| 远程 hand 夹具选型 | Phase C 启动 |
| D-min-5 应用层 proxy 实施细节 | D-min 启动 |
| Q3「季」起算日 | F1 归档 |

## 5. 清单勾选

| ID | 项 | 状态 |
|----|-----|:----:|
| A-盘点 | A2/A3/A4 inventory 归档 | ☑ |
| A1 | 职责矩阵决议（§2） | ☑ |
| A4 定稿 | taxonomy 字段名 + 禁第三套（§3.3） | ☑ |
| A-结段 | 允许开 Phase B | ☑ |

## 6. 批准签字

**批准 Phase A 结段；允许进入 Phase B（Session 事件面）。C/D-min 按规划并行门禁执行。**

| 角色 | 姓名 | 签字 | 日期 |
|------|------|------|------|
| 规划作者 | 朱向群 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 朱向群 | 2026-11-30 |
| 代码 Owner | 朱向群 | 朱向群 | 2026-11-30 |
| CAPABILITIES Owner | 朱向群 | 朱向群 | 2026-11-30 |
