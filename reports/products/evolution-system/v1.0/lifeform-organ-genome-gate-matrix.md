---
doc_type: Spec
doc_id: EVO_SYS_V10_LIFEFORM_MATRIX
status: draft
authority: supporting
created: 2026-11-28
last_reviewed: 2026-11-29
purpose: 生命体类型 × 默认器官包 × 基因座 × 人批路径对照表；落实「可进化体应有可遗传差异与可装配技能」；非 certified；不动生产选模
---

# 生命体 × 器官 × 基因座 × 人批路径（对照表）

> **一句话**：凡进入进化的单位，都应能回答四问——**我是谁 / 有哪些稳定技能 / 允许变什么 / 谁批才能表达**。  
> **性质**：产品与治理对照表（supporting）。对齐 [`system-evolution-domains.md`](./system-evolution-domains.md)、[`organism-boundary-aiplat.md`](./organism-boundary-aiplat.md)、`domains/catalog.yaml`、三试点 `pilots.py`。  
> **诚实锁**：`e5_claimed=false`；本表 **≠** certified；**不改** 全局 `best_model_for_purpose`。  
> **状态列**：`registered` = Registry/试点已挂；`candidate` = 域表候选未登记；`receipt` = 仅回执/台账；`sealed` = 禁止基因组化。

---

## 0. 怎么读这张表

| 列 | 含义 |
|---|---|
| **生命体类型** | 选择与繁殖的单位（不是一次会话、不是一张健康曲线） |
| **系统进化域** | `D.*` 生理分区 |
| **默认器官包** | 稳定能力（Skill/模块/服务）；默认 **不是** 基因 |
| **已登记 / 候选基因座** | 白名单字段空间；仅此可搜、可遗传 |
| **人批路径** | 表达前必须过的门（HUMAN_GATE / 第二道人批 / Canary…） |
| **现状** | 相对「应有基因+个性化技能」的完备度 |

**禁止当作生命体**：单次顾问会话、单次 pipeline run、健康 goal 曲线、未挂 `domain_id` 的临时 JSON。

---

## 1. 主表（优先四类 + 邻接）

| # | 生命体类型 | 标识建议 | 主域 | 默认器官包（技能/模块） | 基因座（已有→候选） | 人批路径 | 现状 | 改善优先级 |
|---|---|---|---|---|---|---|---|---|
| L1 | **执行试点 / 路由生命体** | `genome_id=routing.weights.v1` 等 | `D.exec` | PipelineEngine、Skill 路由、韧性超时 | **registered**：`routing.weights.v1`、`timeout.retry.v1`；**candidate**：`pipeline.stage_combo.v1` | 沙箱搜索 → HUMAN_GATE →（可选）Canary；全局路由须显式 `use_global_router` | 三试点最齐 | P2 扩 stage_combo 登记 |
| L2 | **知识检索生命体** | `retrieval.params.v1` | `D.knowledge` | GraphIndex、Wiki、SECI、检索 syscall | **registered**：`retrieval.params.v1`；**candidate**：`retrieval.rrf_fusion.v1` | HUMAN_GATE；知识写入另走 ontology enqueue（`auto_apply=false`） | 有一试点 Genome | P2 融合权重登记+评测桥 |
| L3 | **顾问实例（含小朱）** | `platform_consultant` + `tenant_id`；`genome_id=consultant.persona.v1` | `D.interaction` | AGENT.md / 说话规矩、简报、个人笔记、反馈提案、SFT 策展 | **registered**：`consultant.persona.v1`（口吻/菜单优先/白话档）；**receipt**：习性笔记、`purpose_bind`、seed_qa；**candidate**：工具白名单扩字段 | 习性可自动；人格基因 / seed / SFT / 绑定 → HUMAN_GATE；默认不改全局选模 | Genome 已登记+人批回执；热路径仍笔记+AGENT | P1 工具白名单字段扩容 |
| L4 | **生成 Agent / 应用运行时** | 生成物 `agent_id` + 部署实例；`genome_id=factory.agent_profile.v1` | `D.factory`（兼 `D.exec`） | 生成 AGENT/Skill 包、daemon_jobs、conformance | **registered**：`factory.agent_profile.v1`（工具策略/装配模式/人批默认）；装配 `build_factory_agent_skill_assembly` 默认 `genes_ref` | 工厂流水线 + `factory_genome` HUMAN_GATE；批准仅回执、不热更新 | Genome 已登记+人批回执；运行时仍静态 | P2 热路径读回执（仍禁默改选模） |
| L5 | **评测 Case Pack 生命体** | `dataset_id` / case pack；`genome_id=eval.retest_policy.v1` | `D.eval` | runs_eval、门禁、holdout 分区 | **registered**：`eval.retest_policy.v1`（补测优先/候选模式/禁自动 apply）；**receipt**：`eval_coverage` | claim 须 holdout+significant；`eval_genome` HUMAN_GATE；不改 runs_eval 门禁 | Genome 已登记+人批回执；补测仍人工 | P2 dry_run 填题与回执联动 |
| L6 | **FDE 交付上下文** | `customer.namespace`；`genome_id=fde.evidence_order.v1` | `D.fde` | 交付计划、证据、签收、工作台页签 | **registered**：`fde.evidence_order.v1`（补齐序/清单严度/签收门）；**receipt**：`fde_evolve` | 进场手勾 + `fde_genome` HUMAN_GATE；不代点部署；覆盖≠accuracy | Genome 已登记+人批回执；计划仍人工推进 | P2 工作台读回执排序 |
| L7 | **上下文 / 记忆策略体** | 租户；`context.layer_budget.v1` / `memory.compression_policy.v1` | `D.context` / `D.memory` | ContextBus、MemoryManager、压缩 | **registered**：两 Genome（沙箱回执）；**receipt**：`context_evolve` / `memory_evolve` | gated；`context_genome`/`memory_genome` HUMAN_GATE；**禁**静默改 ControlProfile | Genome 已登记+沙箱回执；热路径不读改生产 | P2 沙箱探针可选 |
| L8 | **模型 purpose 策略体** | purpose 名（非模型名） | `D.model` | ModelManager、`best_model_for_purpose` 管道 | **candidate**：purpose 权重；**禁区**：默改全局选模链 | 高门禁；顾问覆盖仅 env+回执 | 故意收紧 | P3 保持；禁止当默认改善项 |
| L9 | **进化代谢自身** | evo_compute 协处理器 | `D.evolution` | Registry、预算、沙箱、门禁、台账 | **candidate**：种群规模/预算上限（须人批）；**禁**：关掉 HUMAN_GATE | HUMAN_GATE + 预算；RACI | 门禁有、自基因慎 | P2 预算 Genome 仅草案 |
| L10 | **安全 / 宪法** | — | `D.security` / `D.constitution` | PolicyGate、AIS、架构守卫、编码宪法 | **sealed**（空 Genome）；AIS 仅检测扩增 | 禁止当适应度优化目标 | 正确密封 | **不改善为开放基因** |

---

## 2. 「个性化技能」统一最小契约（跨生命体）

每个生命体（L1–L7 优先）应能导出同一形状的装配描述（文档契约；实现可分期）：

```text
skill_assembly.v1
  lifeform_id:     <稳定 id>
  domain_id:       D.*
  organs:          [ { organ_id, kind: skill|tool|module, version } ]
  genes_ref:       genome_id | null          # 无基因则 null，不得假装
  evaluation_ref:  holdout / goal_id / suite
  gate:            HUMAN_GATE | dual_bind | canary | sealed
  honesty_locks:   { e5_claimed: false, production_model_changed: false, ... }
```

| 规则 | 说明 |
|---|---|
| 技能共享 | 器官来自平台技能库；个性化 = **装配清单 + 已登记 genes** |
| 不可把器官当基因 | Skill 名本身 MUST NOT 作为唯一基因（标准附录） |
| 无 Genome 也可有技能 | 静态能力允许；只是 **不可宣称可进化** |
| 回执 ≠ 基因 | `purpose_bind.json`、`fde_evolve` 回执须升级为 Registry 字段后才算 registered |

---

## 3. 与现有试点的锚点（代码事实）

| genome_id | domain_id | 代码锚点 |
|---|---|---|
| `routing.weights.v1` | `D.exec` | `evo_compute/pilots.py` |
| `timeout.retry.v1` | `D.exec` | 同上 |
| `retrieval.params.v1` | `D.knowledge` | 同上 |
| `consultant.persona.v1` | `D.interaction` | `digital_human/consultant_persona_genome.py` |
| `factory.agent_profile.v1` | `D.factory` | `digital_human/factory_agent_genome.py` |
| `fde.evidence_order.v1` | `D.fde` | `digital_human/fde_evidence_genome.py` |
| `eval.retest_policy.v1` | `D.eval` | `digital_human/eval_retest_genome.py` |
| `context.layer_budget.v1` | `D.context` | `digital_human/context_memory_genomes.py` |
| `memory.compression_policy.v1` | `D.memory` | 同上 |

L1–L7 主表优先 Genome 已齐。L8/L9 仍故意收紧 / 慎自基因。

---

## 4. 建议实施顺序（仍文档→登记→沙箱，不碰全局选模）

| 批次 | 做什么 | 不做 |
|---|---|---|
| **B0** | 本表审阅入库；EvolutionStatus / 域文档互链 | 改生产路由 |
| **B1** | ✅ `consultant.persona.v1` 登记 + 笔记起草 + `persona_genome` 人批回执（`consultant_persona_genome.py`） | 自动改 `best_model_for_purpose` |
| **B2** | ✅ `skill_assembly.v1` 导出；✅ `factory.agent_profile.v1` 登记 + `factory_genome` 人批回执（`factory_agent_genome.py`） | 无 HUMAN_GATE 的热更新；不改全局选模 |
| **B3** | ✅ `fde.evidence_order.v1` + `eval.retest_policy.v1` 登记与人批回执；completion/remediation 可读回执重排 | 把交付完成度当 accuracy；自动改 runs_eval 门禁 |
| **B4** | ✅ `context.layer_budget.v1` + `memory.compression_policy.v1` 沙箱登记与人批回执 | 静默改 ControlProfile / 默认压缩 |

---

## 5. 验收口令（文档级）

任一生命体宣称「可进化」时，检查表：

1. 能指出 **lifeform_id**（非 session）  
2. 有 **器官清单**（可空技能则明说静态）  
3. 有 **genome_id** 或显式「无基因、仅器官」  
4. 有 **gate** 与诚实锁  
5. 健康 goal **未**被写成 genome field  

---

## 6. 相关文档

- [`system-evolution-domains.md`](./system-evolution-domains.md) — `D.*` 域表  
- [`organism-boundary-aiplat.md`](./organism-boundary-aiplat.md) — 第一宿主边界  
- [`domains/catalog.yaml`](./domains/catalog.yaml) — 机读域目录  
- [`genome-fields-crosswalk.md`](./genome-fields-crosswalk.md) — EV01 字段对照  
- [`faq.md`](./faq.md) — 器官 ≠ 基因  
- `aiPlat-core/core/harness/evo_compute/pilots.py` — 三试点事实  
- `docs/products/digital-human/小朱产品定义.md` §1.1 — 顾问可见语气（体验层，≠ Genome）
