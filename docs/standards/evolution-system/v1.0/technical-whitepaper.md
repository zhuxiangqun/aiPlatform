---
doc_type: Standard
status: active
authority: canonical
doc_id: EVO_SYS_V10_WHITEPAPER
purpose: 定义 aiPlat 进化系统 v1.0 目标架构与强制要求
scope_in: 生命体/基因组/候选/适应度/门禁/宿主三端口/协处理器边界/符合性认证（附录 N）
scope_out: 具体实现状态声明、业务域内容、无范围 E5 宣称、任意 Skill 自动变 Gene
owner: 朱向群
version: 1.0.0
last_reviewed: 2026-11-28
review_cycle: 90d
effective_date: 2026-12-12
---
# aiPlat 进化系统技术白皮书 v1.0

> **版本**：v1.0.0 · 批准 2026-11-28 · **生效 2026-12-12**  
> **状态**：`status: active`（ADR Accepted）  
> **性质**：技术标准 / 目标架构（`authority: canonical`）  
> **构成**：正文 + 规范性附录 + `schemas/`（标准包，三者同版本）  
> **批准**：`ADR-EVO-SYS-v1.0-2026-11-28.md`（Accepted）  
> **诚实边界**：不宣称 E5；**标准批准 ≠ 实现 certified**；夹具/套件绿 ≠ 生产 Canary；**系统进化域 ≠ 数字人七域目标**；健康仪表 ≠ 基因组。

---

## 标准声明

### 效力

- **当前**：已批准；**2026-12-12** 起对新进化能力强制适用；  
- **批准记录**：Architecture / Security（非作者）/ Data Governance / Product（见 ADR）；  
- **实现符合性**：必须按第 17 章 / 附录 N 单独认证，不能以「读过标准」或「evo_compute 套件绿」代替。

### 构成

标准包 = **正文 + 规范性附录 + `schemas/`**。附录中的字段名、状态机枚举、错误码、符合性清单与正文同等效力。

### 冲突

- 本标准（批准后）与实现文档冲突：以本标准为准；  
- 本标准与代码冲突：代码是当前事实，须 ADR 修正标准或实现；  
- 无法满足：走 ADR 例外，记录范围、期限与补偿；  
- 与 `aiplat-evolutionary-computation-architecture.md` 冲突：批准后以本标准为准，旧文标 supporting。

---

## 文档地图

| 正文 | 内容 | 对应附录 |
|---|---|---|
| 0–2 | 一页概览、痛点、原则 | — |
| 3 | 业务/技术架构（生命体与协处理器） | A |
| 4 | 生命体定义 | A/J |
| 4.3 | **系统进化域（全系统域表）** | A/K |
| 5 | 基因组与基因 | B |
| 6 | 候选、状态机、血缘 | C |
| 7 | 适应度与数据集分区 | D |
| 8 | 宿主三端口 | E |
| 9 | 算法角色（DE/ES/GA/AIS/GP） | F |
| 10 | 门禁、Canary、回滚 | G |
| **11** | **进化管理（元治理 / 运营）** | **L** |
| 12 | 健康仪表（传感面；含数字人切片） | H |
| 13 | 安全与多租户 | I |
| 14 | 质量与声明边界 | O |
| 15 | 路线图 | — |
| 16 | 迁移与采用 | — |
| 17 | 符合性认证 | N |
| 18 | 实施参考（非规范） | — |
| 19 | 结论 | — |

> 阅读顺序：决策者 0–4.3、11、14–17、19；架构师全篇 + 域表 + 进化管理；工程师 4–13 + 附录；运营/审批人重点 **§11 + 附录 L**；宿主接入方 4.3、8 + E/K。

---

## 0. 先看一页

进化系统要解决的不是「再做一个自优化开关」，而是：

> **在明确边界内，让可度量组件产生候选变异，经选择与人批后安全表达，并保留完整血缘与回滚。**

失败模式：

- **把器官当基因**：任意 Skill/Prompt 被当成可进化对象，无白名单、无评测；  
- **把体检表当基因组**：健康 KPI（含数字人仪表切片）被误当成变异位点；  
- **用局部仪表定义全域**：把顾问可见的若干目标当成「系统只有这些域」；  
- **无门禁自然选择**：沙箱分数直接写生产（E5 幻觉）；  
- **无宿主适配的「通用进化」**：没有 Genome/Evaluate/Apply，却宣称可进化任意系统。

aiPlat 进化系统目标链路：

> **划分系统进化域 →（管理：实验/预算/冻结）→ 登记 Genome → 沙箱搜索 → 适应度 → 安全门 → HUMAN_GATE → Canary/表达 → 监控/回滚/退役 → 复盘。**

定位：

> **进化协处理器（Evolution Coprocessor）** — 辅助宿主进化；不取代宿主的执行权、策略权与合同边界。  
> **域**是生命体的生理分区；**进化管理**是对可变面与实验运营的元治理（`D.evolution`），不是再堆算法。

---

## 1. 八类痛点（摘要）

1. Skill/工具静态，能力边界在安装时冻结；  
2. 经验与最优参数无法在合法通道内传播（或反过来非法传染）；  
3. 「自演进」入口并行，状态词不一致，无法审计；  
4. 单一分数适应度掩盖安全/成本/回归；  
5. 无 holdout，在训练集上「进化」并宣称增益；  
6. 算法被当成立法者，绕过 Policy / 人批；  
7. 把数字人可见台账或局部健康曲线误当成已上线生产进化，或误当成系统域全集；  
8. **有搜索无管理**：无实验对象、无预算运营、无人批 SLA、无冻结/回滚制度。

---

## 2. 十一条原则

| # | 原则 |
|---|---|
| 1 | **先生命体，后基因** — 无边界宿主不得开进化 |
| 2 | **先登记，后搜索** — 无 Genome Registry 条目不得变异 |
| 3 | **器官 ≠ 基因** — Skill/ContextBus/Policy 正文默认不可基因组化 |
| 4 | **评估先于选择** — 无可复现评估不得进种群排名 |
| 5 | **沙箱先于生产** — 默认可观察、默认可不写全局 |
| 6 | **多目标 + 硬约束** — 安全/合规一票否决 |
| 7 | **人工门不可绕过** — **任何**生产表达 MUST 经 HUMAN_GATE（未过期）；`risk_class` 不得豁免人批 |
| 8 | **血缘与回滚** — 无 parent/evidence/rollback 不得上线 |
| 9 | **预算有上限** — 进化代谢不得拖死宿主 |
| 10 | **非 E5** — `e5_claimed` 默认 false；禁止无证据宣称生产自主进化 |
| 11 | **进化必须被管理** — 可变面、实验、预算、人批队列、冻结窗、回滚演练有运营与审计；管理 ≠ 拆门禁 |

---

## 3. 架构

### 3.1 逻辑分层

```text
Experience     进化状态台 / 数字人简报 / 诊断页（可见生命体征）
Coprocessor    Genome Registry · Orchestrator · Fitness · Sandbox · Lineage
Host Ports     GenomePort · EvaluatePort · ApplyPort
Host Organism  执行/知识/评测/FDE/治理等闭环与器官
Governance     Safety Gate · HUMAN_GATE · Budget · Tenant · Audit
```

### 3.2 协处理器与宿主

| 组件 | 职责 | MUST NOT |
|---|---|---|
| 进化协处理器 | 登记、搜索、排名、门禁协议、血缘存储契约 | 直接理解宿主全部业务代码；默认写生产 |
| 宿主 | 定义基因、提供评测、执行表达与回滚 | 自建第二套候选状态机语义 |
| 算法插件 | 在合法基因空间搜索 | 修改状态机或跳过门禁 |

入口唯一性（批准后 MUST）：

- Canonical 能力面经 **CoreFacade 进化/evo_compute API**（或继任唯一门面）；  
- 禁止平行「另一套自优化引擎」对外宣称同一语义。

---

## 4. 生命体（Organism）

### 4.1 定义

**进化生命体** = 在明确边界内、可持续感知自身状态、产生候选变异、经选择后改变行为，且变更可审计、可回滚的运行主体。

在 aiPlat 第一宿主中：

```text
生命体 = 企业大脑运行时（平台 OS）
  ├─ 可见人格面：数字人（如小朱）— 台账与口述接口
  ├─ 五条闭环：执行 · 评测 · 知识 · FDE · 治理
  └─ 能力栈器官：本体 / SECI / ContextBus / Quality / … / 编码宪法
```

其他系统若接入本标准，**各自定义自己的生命体边界**（租户、服务、产品），但 MUST 声明：

- 物种禁区（不可进化对象）；  
- 审批角色；  
- 生产写权限模型。

### 4.2 物种禁区（MUST NOT 基因组化）

```text
PolicyGate 规则本体（未经宪法级 ADR）
核心运行时 / harness 内核源码
客户合同与授权参数
Prompt 全文作为无边界自由文本基因
鉴权 / run_id·trace_id·request_id 语义
D.constitution（宪法域）上的任何「适应度优化」
```

### 4.3 系统进化域（全系统视角 · MUST 理解）

**系统进化域**是生命体的生理分区，用来组织：器官（Organ）、基因座（Genome）、健康传感（Health）。

三者禁止混用：

| 概念 | 是什么 | 不是什么 |
|---|---|---|
| 业务域 | ontology/租户业务分区（如 `lock-service`） | 进化生理分区 |
| **系统进化域** | `D.exec` / `D.knowledge` / … | 数字人七张目标卡 |
| 健康目标 goal | 域上的 KPI 传感器 | Genome 字段 |

aiPlat 第一宿主域表（摘要；全文见测量文档）：

| domain_id | 名 | 可变级 | 要点 |
|---|---|---|---|
| `D.exec` | 执行 | open | 路由/韧性/Pipeline；已有试点 Genome |
| `D.knowledge` | 知识 | open | 检索/SECI/案例；`retrieval.params` |
| `D.context` | 上下文 | gated | ContextBus；默认可测、慎变实现 |
| `D.memory` | 记忆 | gated | 压缩等；默认可回执-only |
| `D.eval` | 评测 | open | 覆盖/门禁/金标 |
| `D.fde` | 交付 | open | 证据与签收（≠ accuracy） |
| `D.quality` | 质量 | gated | 多为适应度输入，少直接基因组化 |
| `D.interaction` | 交互顾问 | gated | 数字人/SFT/台账 |
| `D.model` | 模型算力 | gated | 默认不改全局选模 |
| `D.governance` | 治理 | gated | 诊断/配额/审计 |
| `D.security` | 安全免疫 | sealed* | 检测可扩增；禁自动修生产 |
| `D.factory` | 应用工厂 | gated | 生成物侧经三端口 |
| `D.infra` | 基础设施 | gated | 与执行部分重叠；禁路径/型号基因 |
| `D.constitution` | 宪法 | **sealed** | 守卫与层契约；禁止 Genome |
| `D.evolution` | 进化代谢 | gated | 协处理器自身预算/试点就绪 |

\* `D.security`：AIS 检测-open，策略本体 sealed。

**数字人「七域目标」**：仅为 `D.interaction/eval/fde/knowledge/evolution/memory/context` 上 Health 传感器的**可见切片**，不定义系统有哪些域，也不穷尽 `D.model/security/factory/quality/governance/infra/constitution`。

权威展开（草案）：

- 叙述：`reports/products/evolution-system/v1.0/system-evolution-domains.md`  
- 机读：`reports/products/evolution-system/v1.0/domains/catalog.yaml`  
- 传感：`reports/products/evolution-system/v1.0/health-goals-catalog.md`  
- 交叉：`reports/products/evolution-system/v1.0/standards-crosswalk.md`  

批准后升格进附录 K。

---

## 5. 基因组与基因

### 5.1 定义

| 术语 | 含义 |
|---|---|
| **Genome** | 可进化对象契约：字段白名单、类型/范围、约束、评估集、owner、回滚方式、**所属系统进化域** |
| **genes** | Genome 字段上的一组具体取值（等位基因实例） |
| **Candidate** | genes + 血缘 + 适应度证据 + 状态机位置 + 主 `domain_id` |
| **Skill / Tool** | 器官；仅其**已登记**的组合/权重/参数方可作为基因 |

### 5.2 要求

- 每个 Genome MUST 有 `genome_id`、`target`、`representation`、`fields[]`、`owner`、`evaluation_profile`、`rollback`；  
- 每个 Genome SHOULD 声明 `domain_id`（系统进化域）；批准后的次要版本可升为 MUST；  
- `mutable: false` 或域可变级为 `sealed` 的 Genome MUST NOT 进入搜索；  
- 变异 MUST 落在字段白名单与约束内（约束修复后仍违规 → 淘汰）。

首批参考试点（实现事实，非本标准唯一允许集）：

| genome_id | domain_id |
|---|---|
| `routing.weights.v1` | `D.exec` |
| `timeout.retry.v1` | `D.exec` |
| `retrieval.params.v1` | `D.knowledge` |

---

## 6. 候选、状态机、血缘

候选状态机以附录 C 为 SSOT（**C.1 枚举 + C.3 迁移表 + C.4 批准时效**）。  
禁止使用已废除状态词（如单独的 `evaluated`、无来源的 `REJECTED`）作为规范新写状态。  
自动拒绝与人工拒绝 MUST 分词：`SAFETY_REJECTED` / `HUMAN_REJECTED`。

血缘 MUST 含：`candidate_id`、`genome_id`、`parent_ids`（可空仅创世）、`mutation`（或算法标签）、`generation`、证据引用、`honesty_locks`（对外回执）。

---

## 7. 适应度与数据集

适应度是**向量**，不是单一分数（附录 D）。

数据集分区 MUST 预注册并冻结版本：

| 分区 | 用途 |
|---|---|
| tune | 搜索 |
| validate | 选型 / 早停 |
| holdout | 最终增益报告；进化循环 MUST NOT 读取标签/分数 |
| regression | 上线前后回归门 |

进化增益 MUST 在 holdout 上报告，并带置信区间或显式 `unavailable` 理由。  
无 holdout 报告 → `claim_eligible` MUST 为 false（附录 O）；此项为 **Core EV07**，不是可选项。

---

## 8. 宿主三端口（辅助任意系统的前提）

任意宿主接入本协处理器 MUST 提供：

```text
GenomePort    登记/查询 Genome 契约
EvaluatePort  evaluate(candidate, partition) → fitness + evidence
ApplyPort     express(candidate, env) / rollback(candidate_id)
```

无三端口而宣称「可进化任意系统」= 不合规。  
跨宿主传播（类水平基因转移）v1.0 **仅允许**元数据/证据包交换；生产表达 MUST 再经目标宿主 Apply + HUMAN_GATE。

文档模板（非程序）：

- 第一宿主边界：`reports/products/evolution-system/v1.0/organism-boundary-aiplat.md`
- 第二宿主填空：`reports/products/evolution-system/v1.0/host-adapter-template.md`
- 示例：`reports/products/evolution-system/v1.0/examples/`

---

## 9. 算法角色

| 算法 | 角色 | MUST / SHOULD |
|---|---|---|
| DE / ES | 连续参数主搜索 | SHOULD（Core 试点） |
| PSO | 基线对照 | MAY；MUST NOT 单独宣称优于 DE/ES |
| GA | 离散组合 / 结构 | SHOULD（Extended） |
| AIS | 异常免疫检测 | SHOULD 检测；MUST NOT 自动修复上线 |
| GP | 受限 DSL / 规则树 | MAY；MUST NOT 生成核心代码 |

算法是**搜索器**，不是立法者：不得改写状态机、不得跳过 Safety/HUMAN_GATE。

---

## 10. 门禁、Canary、回滚

```text
Safety Gate（自动）→ HUMAN_GATE（人工）→ APPROVED（有时效）→ Canary → Production 表达
```

- Safety 通过 ≠ 人工批准；  
- **任何生产表达 MUST 经 HUMAN_GATE 且批准未 EXPIRED**（附录 G.0）；低风险不得跳过；  
- Canary 默认沙箱 / 非全局路由；`production_write=true` MUST 显式授权（EV12）；  
- AIS 默认检测-only（EV13）；  
- 任何生产表达 MUST 有回滚计划或 `rollback_unavailable`+理由；失败可 ROLLED_BACK / RETIRED。

---

## 11. 进化管理（元治理 / 运营）

有算法无管理，进化会变成「后台偷跑」或「人批黑洞」。本标准要求把进化当作**可运营对象**管理。

### 11.1 管什么

域可变级、Genome 生命周期、**实验（Experiment）**、预算、HUMAN_GATE 队列、表达授权、监控回滚、台账血缘、健康切片话术、协处理器入口唯一性。

### 11.2 谁管（RACI 摘要）

| 角色 | 要点 |
|---|---|
| Domain / Genome Owner | 域是否开实验；Genome 边界与评估集 |
| Evolution Operator | 执行离线搜索、盯预算、组人批材料 |
| Human Approver | 批准/拒绝/退回；与 Genome Owner 职责分离 |
| Security | 高风险与 `production_write` 一票否决 |
| Architecture / Product | 标准、宪法域、对外宣称边界 |

### 11.3 怎么管（最小闭环）

```text
提案实验 → 确认 Genome → 批预算 → 离线搜 → Safety → HUMAN_GATE
  → 表达（默认非生产写）→ 监控 → 退役/回滚 → 复盘
```

- 无 `experiment_id` / 预算绑定的搜索 = 不合规；  
- 须支持**冻结窗**（大促/发布周只许回滚）；  
- HG 积压、预算耗尽、回滚率是 **`D.evolution` 管理 KPI**；  
- 管理进化 **MUST NOT** 等于「优化掉 HUMAN_GATE / 宪法」。

权威展开（草案）：`reports/products/evolution-system/v1.0/evolution-management.md`。  
规范性摘要：附录 L。

---

## 12. 健康仪表（传感面，非基因、非域定义）

健康仪表 = 各**系统进化域** Health 切面上的 KPI / 曲线 / 缺测标记的聚合视图。

来源包括但不限于：

- 五闭环成熟度 KPI；  
- Quality Bus / 评测门禁；  
- 数字人目标切片（历史称「七域」——仅切片）；  
- `goal_metrics` 等时间序列；  
- 进化代谢自身（预算、人批积压、试点就绪）。

规则：

- **用途**：决定是否开实验、是否缺测、是否退役建议；  
- **MUST NOT**：被当成 Genome 字段直接变异；  
- **MUST NOT**：用某一产品切片（如顾问七目标）定义「系统域全集」；  
- 缺测 MUST 诚实标记（如 `baseline_missing`），禁止回填假曲线；  
- 每个 goal SHOULD 标注所属 `domain_id`。

---

## 13. 安全与多租户

- 进化请求 MUST 透传 tenant/actor；  
- 跨租户候选/基因组 MUST 拒绝或显式授权并审计；  
- 表达路径若调用工具/技能，MUST 走 PolicyGate；  
- 禁止进化结果静默改动鉴权与 ID 透传语义。

---

## 14. 质量与声明边界

禁止声明：

- E5 / 生产无门禁自主进化；  
- 无 holdout 的「进化增益」对外承诺；  
- 套件绿 = Gate 完成 = certified；  
- Skill 已 Gene 化（除非该能力已登记 Genome 并有评测）；  
- 「已管理进化」但无人批队列/预算/实验对象。

允许声明：

- 范围限定、可复现的离线增益（绑定 `evaluation_profile` 版本）；  
- 「HUMAN_GATE 待批 / 已回滚」类台账事实；  
- 「协处理器辅助宿主 X 的 Genome Y」类工程结论；  
- 进化运营 KPI（积压、预算耗尽率、回滚演练完成）类管理结论。

---

## 15. 路线图（摘要）

```text
Draft → Core 可认证（EV01–EV07：Registry + 状态机 + 三端口 + 门禁 + 血缘/预算 + holdout 隔离/增益诚实 + N.2.1）
     → Extended（算法、域/仪表分离、唯一门面、domain_id 标注、**实验对象与 HG 运营**、production_write 授权、AIS）
     → Operational（多宿主、**冻结窗/回滚演练制度**）
```

不追求：开放无审的水平基因感染式生产传播；不追求无运营的「全自动进化」。

---

## 16. 迁移与采用

- 既有 `evo_compute` / 数字人进化台账：映射到本标准对象；冲突开 ADR；  
- 新宿主：先写 Genome + Evaluate + Apply 适配，再开搜索；  
- 旧「自优化」入口：shim → 唯一门面，或标明非认证面；  
- 同步建立 Domain/Genome Owner 与 Approver 名册（可先文档 RACI）。

---

## 17. 符合性认证

- 机读权威：附录 N + `schemas/conformance-checklist.yaml`；  
- `exists` / `core_ready` ≠ `certified`；  
- `core_ready` 另须附录 **N.2.1** 负向用例 + Domain/Genome Owner·Approver 名册（N.2.2 属 Extended）；  
- 认证须非作者批准记录 + 证据包（`approval_record.evidence_pack_refs`）；  
- 批准人：Architecture / Security（非作者）/ Product；Data Governance MAY 会签。

---

## 18. 实施参考（非规范）

见 `docs/architecture/plans/evolution-system-v1.0-implementation-plan.md`。  
既有轨：`aiplat-evolution-implementation-plan.md`（supporting）。  
测量证据：`reports/products/evolution-system/v1.0/`（`exists` ≠ `certified`）。  
进化管理：`evolution-management.md`；入口盘点：`entrypoints-inventory.md`；状态映射：`status-mapping.md`。  
文档完成声明：同目录 `DOC_COMPLETE.md`。

---

## 19. 结论

进化系统标准把「生命体、系统进化域、基因、选择、门禁、**进化管理**、协处理器」写成契约：

> **先有有边界的生命体，再划分生理域，再在域内登记基因；算法只在合法空间搜索；人批与回滚不可缺少。**  
> **进化必须被管理**：实验、预算、队列、冻结、复盘 —— 管理是约束与可见性，不是拆掉约束。  
> **域是全系统生理分区，不是顾问界面上的七张目标卡。**  
> **可辅助任意系统——当且仅当该系统提供三端口；不可无适配地进化黑盒。**

没有域边界不得宣称系统级进化；没有 Genome 不得搜索；没有实验与预算不得偷跑；没有证据不得宣称增益；没有人工门不得写生产。

**文档阶段**：本标准包草案已可评审（`DOC_COMPLETE.md`）。批准、程序改造与认证另轨。
