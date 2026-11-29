---
doc_type: Reference
doc_id: EVO_SYS_V10_HEALTH_GOALS
status: draft
authority: supporting
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 健康目标（传感）目录 — 按系统进化域组织；含数字人切片与缺口
---
# 健康目标目录（Health Goals）

> Health = 域的传感面。  
> **goal ≠ Genome**；**顾问可见切片 ≠ 域全集**。  
> 本文件只做文档编目；测量实现另批。

## 1. 已出现在数字人仪表切片的目标

| goal_id | domain_id | 说明 |
|---|---|---|
| `consultant.sft_quality.v1` | `D.interaction` | 好评/结构 holdout |
| `eval.coverage.v1` | `D.eval` | 能力覆盖 |
| `fde.evidence.v1` | `D.fde` | 交付证据覆盖 |
| `knowledge.case_fitness.v1` | `D.knowledge` | 案例适应度 |
| `evo.pilot_sandbox.v1` | `D.evolution` | 三试点就绪 |
| `memory.compression_fitness.v1` | `D.memory` | 压缩节省比 |
| `context.bus_layer_success.v1` | `D.context` | ContextBus 层 ok 率 |

## 2. 建议补齐的传感（按域 · 文档建议）

> 下列为**建议**，不是已实现宣称。

| domain_id | 建议 goal / KPI | 用途 |
|---|---|---|
| `D.exec` | `exec.success_rate.v1` / `exec.latency_p95.v1` | 决定是否开路由/超时实验 |
| `D.model` | `model.health_cost.v1` | 选模成本与健康；高门禁 |
| `D.quality` | `quality.bus_score.v1` | 跨域适应度输入 |
| `D.governance` | `gov.discovery_fix_rate.v1` | 治理闭环开实验门槛 |
| `D.security` | `sec.violation_rate.v1` | 硬约束输入；不可「优化掉」门禁 |
| `D.factory` | `factory.wiring_ready.v1` | 生成物接线 |
| `D.infra` | `infra.availability.v1` | 容量/可用性 |
| `D.constitution` | `const.guard_pass.v1` | 守卫通过率（**禁止**当适应度去关掉守卫） |
| `D.evolution` | `evo.budget_headroom.v1` / `evo.hg_backlog.v1` | 代谢是否过载 |

## 3. 仪表产品原则

1. 顾问/诊断 UI 可继续展示切片，但文案 MUST 标明「健康切片，非系统域全集」。  
2. 新 goal MUST 填 `domain_id`。  
3. `baseline_missing=true` 时 MUST NOT 画假趋势当增益。  
4. 同一 `domain_id` 可有多 goal；一个 goal 不得挂两个主域（次要域用 `x-secondary_domains`）。

## 4. 与 Fitness 的关系

| Health goal | Fitness 向量 |
|---|---|
| 域级「好不好」 | 种群内比较的多目标分量来源之一 |
| 可缺测 | 缺测 ≠ 硬约束通过 |
| 不替代 Safety | `safety_violations` / `policy_violations` 仍一票否决 |
