---
doc_type: Reference
doc_id: EVO_SYS_V10_SYSTEM_DOMAINS
status: draft
authority: supporting
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 全系统进化域定义（不限于数字人七域目标）；标准正文引用
---
# 系统进化域（System Evolution Domains）

> **定位**：进化标准里的「域」= 生命体上的**生理分区**，用来组织健康传感、可进化基因座与稳定器官。  
> **不是**：业务 ontology 的 `domain_id`（如 `lock-service`）。  
> **不是**：数字人管理端「七域目标」卡片（那是健康仪表的一个**可见切片**）。  
> **本轮仅文档**；登记 Genome / 改代码另批。

---

## 0. 三层含义，禁止混用

| 用语 | 含义 | 例子 |
|---|---|---|
| **业务域** | 本体/租户业务分区 | `lock-service`、`fde-delivery` |
| **系统进化域** | 本文件定义的生理分区 | `D.exec`、`D.knowledge` |
| **健康目标（goal）** | 某进化域上的可测 KPI | `eval.coverage.v1`；可挂在仪表上 |

```text
业务域 ⊂ 宿主数据空间
系统进化域 ⊂ 生命体生理结构
健康目标 ⊂ 进化域的传感面
Genome    ⊂ 进化域的可遗传位点（须登记）
```

数字人「七域」= 若干健康目标的产品打包，**覆盖 ≠ 穷尽**系统进化域。

---

## 1. 域的定义

**系统进化域** = 生命体内一组功能相关的器官 + 可选基因组 + 健康指标的命名分区，满足：

1. 有清晰职责边界（与其它域接口可述）；  
2. 有至少一类**健康传感**（可缺测，但不可假造）；  
3. **默认可变面为空**——只有登记 Genome 后才允许搜索；  
4. 可单独决定「是否开进化实验」而不强迫全机突变。

每个域有三个切面：

| 切面 | 问题 | 产物 |
|---|---|---|
| **Organ（器官）** | 稳定实现是什么？ | Skill/模块/服务 |
| **Genome（基因座）** | 允许变异什么？ | Registry 中的 genome_id 列表（可空） |
| **Health（传感）** | 好不好、缺不缺数据？ | goal / KPI / 曲线 |

---

## 2. 全系统域表（aiPlat 第一宿主）

> `domain_id` 为稳定标识；中文名为可读名。  
> **可变级**：`open` 可登记低风险 Genome；`gated` 高门禁；`sealed` 默认禁变（宪法/免疫）。

| domain_id | 可读名 | 主要对齐 | 可变级 | 器官（例） | 基因座（例，已有/候选） | 健康传感（例） |
|---|---|---|---|---|---|---|
| `D.exec` | 执行域 | 执行闭环 | open | PipelineEngine、路由、韧性 | `routing.weights.v1`、`timeout.retry.v1`；候选：阶段组合（GA） | 成功率、p95、重试成本 |
| `D.knowledge` | 知识域 | 知识闭环 · 本体/SECI | open | Graph、Wiki、SECI、检索 | `retrieval.params.v1`；候选：RRF/融合权重 | 案例适应度、引用命中、冲突堆积 |
| `D.context` | 上下文域 | ContextBus · 注入总线 | gated | ContextBus、ControlProfile 层预算 | 候选：layer 预算/截断参数（须登记） | 层 ok 率、截断率（`context.bus_layer_success` 属此） |
| `D.memory` | 记忆域 | MemoryManager | gated | Working/Episodic/Semantic、压缩 | 候选：压缩阈值/阈值（须登记；默认仅回执） | 压缩节省比（`memory.compression_fitness`） |
| `D.eval` | 评测域 | 评测闭环 · 评测标准 | open | runs_eval、Case Pack、Gate | 候选：补测策略离散组合 | 覆盖率、门禁指纹绑定、`claim_eligible` |
| `D.fde` | 交付域 | FDE 闭环 · FDE 标准 | open | 交付计划、证据、签收 | 候选：补齐顺序/清单策略 | 证据覆盖、签收状态（≠评测 accuracy） |
| `D.quality` | 质量域 | Quality Bus | gated | 跨子系统评分聚合 | 通常不直接基因组化；消费它域 fitness | 质量分、校准报告引用 |
| `D.interaction` | 交互顾问域 | 数字人 / 体验 | gated | 顾问 Agent、习性、SFT 策展、台账 | 候选：purpose_bind（第二道人批）；非全局选模 | 好评率/holdout 结构门（`consultant.sft_quality`） |
| `D.model` | 模型算力域 | 选模 / 预算 | gated | ModelManager、purpose 解析 | 候选：purpose 权重（高风险）；**默认不改** `best_model_for_purpose` | 模型健康、成本、锁定升降 |
| `D.governance` | 治理域 | 治理闭环 | gated | 诊断、配额、审计、自愈工单 | 候选：告警阈值等；禁改审批语义 | 发现问题率、修复回执、SLA |
| `D.security` | 安全免疫域 | Policy / 租户 / AIS | sealed→检测 open | PolicyGate、AIS、租户隔离 | Genome **默认空**；AIS 签名库可「检测扩增」不可自动修生产 | 违规次数、误报预算、越权拒绝 |
| `D.factory` | 应用工厂域 | Builder / 生成物 | gated | 应用工厂、生成 agent 运行时 | 候选：生成物侧可进化配置（经宿主三端口） | 生成物接线、conformance |
| `D.infra` | 基础设施域 | Infra | gated | 网络、存储、模型运行时 | 部分与 `D.exec` 重叠的超时等；禁硬编码路径/GPU 型号基因 | 可用性、容量 |
| `D.constitution` | 宪法域 | 编码宪法 / 层契约 | **sealed** | karpathy 注入、架构守卫、ID/鉴权规范 | **禁止 Genome** | 守卫绿/红（不合规≠适应度优化目标） |
| `D.evolution` | 进化代谢域 | 协处理器自身 | gated | Registry、预算、沙箱、门禁 | 候选：种群规模/预算上限（须人批）；禁关掉 HUMAN_GATE | 预算耗尽率、候选可复现率、人批积压、试点就绪（`evo.pilot_sandbox`） |

---

## 3. 与「五闭环 / 八层」的对齐

| 闭环（成熟度模型） | 主要进化域 |
|---|---|
| 执行 | `D.exec`、部分 `D.model` / `D.infra` |
| 知识 | `D.knowledge`、`D.context`、`D.memory` |
| 评测 | `D.eval`、`D.quality` |
| FDE 交付 | `D.fde` |
| 治理/自演进 | `D.governance`、`D.security`、`D.evolution` |

| 能力层（企业大脑叙述） | 主要进化域 |
|---|---|
| 本体语义底座 | `D.knowledge`（器官为主；结构变异慎开） |
| 知识创造 SECI | `D.knowledge` |
| 上下文注入总线 | `D.context` |
| 质量评分总线 | `D.quality` |
| FDE 诊断交付 | `D.fde` |
| 治理工程化 | `D.governance` |
| 自演进操作系统 | `D.evolution`（协处理器）+ 各域 Genome |
| 编码宪法 | `D.constitution`（sealed） |

---

## 4. 数字人「七域目标」如何归位（降维切片，非域定义）

| 原七域 goal_id | 归属系统进化域 | 切面 |
|---|---|---|
| `consultant.sft_quality.v1` | `D.interaction` | Health |
| `eval.coverage.v1` | `D.eval` | Health |
| `fde.evidence.v1` | `D.fde` | Health |
| `knowledge.case_fitness.v1` | `D.knowledge` | Health |
| `evo.pilot_sandbox.v1` | `D.evolution` | Health（试点就绪） |
| `memory.compression_fitness.v1` | `D.memory` | Health |
| `context.bus_layer_success.v1` | `D.context` | Health |

结论：

```text
七域目标 = D.interaction/eval/fde/knowledge/evolution/memory/context
           上的一组 Health 传感器打包（顾问可见面）
≠ 系统进化域全集
≠ Genome 列表
```

未进七域卡片、但仍属系统域的例子：`D.model`、`D.security`、`D.factory`、`D.quality`、`D.constitution`、`D.infra`、`D.governance`。

---

## 5. 域级进化策略（如何进化）

| 可变级 | 允许 | 禁止 |
|---|---|---|
| open | 低风险连续/离散 Genome → 沙箱 → 人批 | 无评估集搜索 |
| gated | 同上 + 强制高风险人批 / 默认可回执-only | 静默改默认实现 |
| sealed | 仅检测、审计、守卫 | 登记可变 Genome；用适应度「优化掉」安全/宪法 |

跨域规则：

1. 一次 Candidate MUST 标注主 `domain_id`（可 `x-secondary_domains`）；  
2. 跨域副作用 MUST 在 Safety/人批材料中声明；  
3. `D.security` / `D.constitution` 不得被其它域的增益理由降级。

---

## 6. 域注册表（文档契约，已有机读草案）

- 人读权威：本文件 §2  
- 机读草案：[`domains/catalog.yaml`](./domains/catalog.yaml)（全量 `D.*`）  
- 单域示例：[`examples/domain.D.exec.example.yaml`](./examples/domain.D.exec.example.yaml)  
- 健康目标编目：[`health-goals-catalog.md`](./health-goals-catalog.md)

建议字段形状：

```yaml
domain_id: D.exec
title: 执行域
mutability: open
organs: [pipeline_engine, skill_router]
genomes: [routing.weights.v1, timeout.retry.v1]
health_goals: []   # 可空；由评测/SLO 填
non_goals: [core_harness_source, policy_gate_body]
owner: platform-oncall
```

批准进标准附录 K 后，以附录冻结表 + 版本化 catalog 为准；与 Registry 代码冲突开 ADR。

---

## 7. 反模式

| 反模式 | 应做 |
|---|---|
| 用七域卡片定义「系统有哪些域」 | 用本表 14 域（可增减须 ADR） |
| 一个业务 ontology domain = 一个进化域 | 业务域是数据；进化域是生理 |
| 把 Quality 分当唯一基因 | Quality 是传感/适应度输入 |
| 在 `D.constitution` 上跑 GA | sealed |
| 新能力不声明 domain_id | 登记 Genome 时强制归属 |

---

## 8. 与协处理器的关系

```text
生命体
  └─ 系统进化域[] （本文件）
        ├─ Organ[]
        ├─ Genome[] ──→ 进化协处理器搜索
        └─ Health[] ──→ 仪表 / 是否开实验 / 退役建议
```

协处理器**不拥有**域业务语义；只要求 Candidate/Genome 能标注 `domain_id` 并服从可变级。

**如何运营这些域上的进化**（实验/预算/人批/冻结/回滚）见 [`evolution-management.md`](./evolution-management.md)，不在本表重复。
