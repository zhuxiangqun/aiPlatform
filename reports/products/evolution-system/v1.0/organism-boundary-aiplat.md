---
doc_type: Reference
doc_id: EVO_SYS_V10_ORGANISM_AIPLAT
status: draft
authority: supporting
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: aiPlat 第一宿主「生命体边界」一页纸（标准附录 A）；域定义见 system-evolution-domains.md
---
# OrganismBoundary — aiPlat（第一宿主）

> 对应进化系统标准 §4 / 附录 A/K。  
> **系统进化域全集**见 [`system-evolution-domains.md`](./system-evolution-domains.md)。  
> **不是**业务 ontology 域表；**不是**数字人七目标卡片。

## 1. 生命体是谁

```text
名称：aiPlat 企业大脑运行时
可见人格面：数字人（小朱）— 台账 / 口令 / 简报 / 健康切片
闭环：执行 · 评测 · 知识 · FDE · 治理
生理分区：D.exec … D.evolution（见域表）
```

## 2. 系统进化域（摘要）

| 可变级 | 域 |
|---|---|
| open | `D.exec` `D.knowledge` `D.eval` `D.fde` |
| gated | `D.context` `D.memory` `D.quality` `D.interaction` `D.model` `D.governance` `D.factory` `D.infra` `D.evolution` |
| sealed / 检测 | `D.constitution`（全 sealed）；`D.security`（策略 sealed，AIS 检测可文档化扩增） |

完整 Organ/Genome/Health 切面 → 域表文档 §2。

## 3. 物种禁区（MUST NOT 基因组化）

| 禁区 | 所属 |
|---|---|
| PolicyGate 规则本体 | `D.security` sealed |
| harness / 核心运行时源码 | `D.constitution` / 执行内核 |
| 客户合同与授权参数 | 法务（跨域禁区） |
| Prompt 全文无约束自由文本 | 多域禁区 |
| 鉴权与 run_id/trace_id/request_id 语义 | `D.constitution` |
| 全局 `best_model_for_purpose` 默认链 | `D.model`（默认可测不可默改） |

## 4. 已试点基因座（属域）

| genome_id | domain_id |
|---|---|
| `routing.weights.v1` | `D.exec` |
| `timeout.retry.v1` | `D.exec` |
| `retrieval.params.v1` | `D.knowledge` |
| `consultant.persona.v1` | `D.interaction`（交互 Genome；非 §9 三试点；批准仅回执） |
| `factory.agent_profile.v1` | `D.factory`（生成 Agent 档案；批准仅回执；不热更新运行时） |
| `fde.evidence_order.v1` | `D.fde`（证据补齐顺序；批准仅回执；覆盖≠accuracy） |
| `eval.retest_policy.v1` | `D.eval`（补测优先级；批准仅回执；不改 runs_eval 门禁） |
| `context.layer_budget.v1` | `D.context`（层预算；沙箱回执；不改 ControlProfile） |
| `memory.compression_policy.v1` | `D.memory`（压缩策略；沙箱回执；不静默改默认） |
| `evo.budget_limits.v1` | `D.evolution`（预算档草案回执；不改 policy / 不关 HUMAN_GATE） |
| `pipeline.stage_combo.v1` | `D.exec`（阶段组合；沙箱回执；不改 Pipeline / 全局路由） |
| `retrieval.rrf_fusion.v1` | `D.knowledge`（RRF 融合档；沙箱回执；不改检索热路径） |
| `evo.population_size.v1` | `D.evolution`（种群档草案回执；不改 orchestrator 默认） |

跨生命体「器官 / 基因 / 人批」完备度与改善顺序 → [`lifeform-organ-genome-gate-matrix.md`](./lifeform-organ-genome-gate-matrix.md)。

## 5. 器官（默认非基因）

Skill、Tool、MCP、ContextBus、MemoryManager、SECI、Wiki、Quality Bus、数字人 AGENT.md、Builder 生成物运行时 ——  
只有参数/组合被登记为 Genome 并标注 `domain_id` 后，取值才是 genes。

## 6. 健康仪表（选择压；切片≠全集）

- **全系统**：五闭环 KPI、Quality、评测门禁、进化代谢（预算/人批/试点）  
- **顾问可见切片**：历史「七域」goal → 映射到 `D.interaction/eval/fde/knowledge/evolution/memory/context`（域表 §4）  
- **禁止**：用切片定义「系统有哪些域」；禁止把 `goal_id` 当 genome field  

## 7. 审批与生产写

| 动作 | 门 |
|---|---|
| 沙箱搜索 / 离线排名 | 预算 + Safety；须知主 `domain_id` |
| 待批 / 生产表达 | HUMAN_GATE |
| 全局路由 Canary | 显式 `use_global_router` + 可审计 `production_write` |
| 宣称 E5 / certified | 禁止（无 ADR） |

## 8. 诚实锁默认

```text
e5_claimed: false
certified: false
production_write: false
feeds_production_routing: false
claim_eligible: false
```
